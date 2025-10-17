# Copyright 2025 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

"""Vertex AI Search tool with OAuth support for Google Drive in AgentSpace."""

import json
from typing import Optional

import requests
from google.adk.auth.auth_credential import AuthCredential
from google.adk.tools import FunctionTool
from google.adk.tools.tool_context import ToolContext

from .logging_config import get_logger
from .settings import AgentSettings, VertexSearchSettings

logger = get_logger(__name__)


def _perform_search(
    query: str,
    access_token: str,
    settings: VertexSearchSettings,
    use_answer_api: bool = True
) -> str:
    """
    Core search implementation using Discovery Engine API.
    
    Uses the answer API by default for AI-generated answers with citations.
    Falls back to search API if answer API is disabled.
    
    Args:
        query: The search query string
        access_token: OAuth access token for authentication
        settings: Vertex Search configuration settings
        use_answer_api: Whether to use the answer API (default: True)
        
    Returns:
        Formatted search results or AI-generated answer with citations
        
    Raises:
        requests.exceptions.RequestException: For network errors
        ValueError: For configuration errors
    """
    # Get the serving config path
    engine_path = settings.get_search_engine_path()
    if not engine_path:
        raise ValueError("Unable to construct search engine path")
    
    # Prepare headers with authentication
    headers = {
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    }
    
    if use_answer_api:
        # Use the answer API for AI-generated answers
        url = f"{settings.base_url}/{settings.api_version}/{engine_path}/servingConfigs/default_search:answer"
        
        payload = {
            "query": {
                "text": query
            },
            "session": f"{engine_path}/sessions/-",  # New session
            "answerGenerationSpec": {
                "modelSpec": {
                    "modelVersion": "stable"
                },
                "promptSpec": {
                    "preamble": "You are a helpful assistant. Answer the question based on the search results."
                },
                "includeCitations": True,
                "answerLanguageCode": "en"
            },
            "searchSpec": {
                "searchParams": {
                    "maxReturnResults": 10
                }
            }
        }
        
        logger.info(f"Getting AI answer for query: {query}")
        logger.debug(f"Answer URL: {url}")
        logger.debug(f"Answer Payload: {json.dumps(payload, indent=2)}")
        
        response = requests.post(url, json=payload, headers=headers, timeout=60)
        
        if response.status_code != 200:
            logger.error(f"Answer API error: {response.status_code} - {response.text}")
            raise requests.exceptions.HTTPError(
                f"Answer API failed with status {response.status_code}",
                response=response
            )
        
        result = response.json()
        logger.debug(f"Answer response: {json.dumps(result, indent=2)}")
        
        return _format_answer_results(result)
    
    else:
        # Use the search API for traditional search results
        url = f"{settings.base_url}/{settings.api_version}/{engine_path}/servingConfigs/default_search:search"
        
        payload = {
            "query": query,
            "pageSize": 10,
            "queryExpansionSpec": {
                "condition": "AUTO"
            },
            "spellCorrectionSpec": {
                "mode": "AUTO"
            },
            "contentSearchSpec": {
                "snippetSpec": {
                    "returnSnippet": True
                },
                "extractiveContentSpec": {
                    "maxExtractiveAnswerCount": 1,
                    "maxExtractiveSegmentCount": 1
                }
            }
        }
        
        logger.info(f"Searching with query: {query}")
        logger.debug(f"Search URL: {url}")
        logger.debug(f"Search Payload: {json.dumps(payload, indent=2)}")
        
        response = requests.post(url, json=payload, headers=headers, timeout=60)
        
        if response.status_code != 200:
            logger.error(f"Search API error: {response.status_code} - {response.text}")
            raise requests.exceptions.HTTPError(
                f"Search failed with status {response.status_code}",
                response=response
            )
        
        result = response.json()
        logger.debug(f"Search response: {json.dumps(result, indent=2)}")
        
        return _format_search_results(result)


def _format_answer_results(result: dict) -> str:
    """Format AI-generated answer results from Answer API response."""
    formatted = []
    
    # Get the answer object
    answer = result.get('answer', {})
    
    # Add the AI-generated answer text
    answer_text = answer.get('answerText', '')
    if answer_text:
        formatted.append("Answer:")
        formatted.append(answer_text)
        formatted.append("")  # Empty line
    else:
        return "No answer could be generated for your query."
    
    # Add citations if available
    citations = answer.get('citations', [])
    if citations:
        formatted.append("Sources:")
        for i, citation in enumerate(citations, 1):
            sources = citation.get('sources', [])
            for source in sources:
                title = source.get('title', 'Unknown')
                uri = source.get('uri', '#')
                formatted.append(f"{i}. {title}")
                formatted.append(f"   {uri}")
        formatted.append("")  # Empty line
    
    # Add references (search results used)
    references = answer.get('references', [])
    if references:
        formatted.append("Referenced Documents:")
        for i, ref in enumerate(references, 1):
            doc = ref.get('document', {})
            derived_data = doc.get('derivedStructData', {})
            title = derived_data.get('title', 'No Title')
            link = derived_data.get('link', '#')
            formatted.append(f"{i}. {title} ({link})")
    
    return "\n".join(formatted)


def _format_search_results(result: dict) -> str:
    """Format search results from API response."""
    if 'results' not in result or len(result['results']) == 0:
        return "No results found."
    
    formatted = []
    
    # Add search summary if available
    if 'summary' in result and result['summary'].get('summaryText'):
        formatted.append(f"Search Summary: {result['summary']['summaryText']}\n")
    
    # Format each result
    for i, item in enumerate(result['results']):
        doc = item.get('document', {})
        derived_data = doc.get('derivedStructData', {})
        
        title = derived_data.get("title", "No Title")
        link = derived_data.get("link", "#")
        formatted.append(f"Result {i+1}: {title} ({link})")
        
        # Add snippets
        snippets = derived_data.get("snippets", [])
        for snip in snippets:
            if snip.get("snippet"):
                formatted.append(f"  Snippet: {snip['snippet']}")
        
        # Add extractive segments
        segments = derived_data.get("extractive_segments", [])
        for seg in segments:
            page_num = seg.get("pageNumber", "")
            content = seg.get("content", "")
            if content:
                page_info = f" (Page {page_num})" if page_num else ""
                formatted.append(f"  Segment{page_info}: {content}")
    
    return "\n".join(formatted)


def search(query: str, tool_context: ToolContext) -> str:
    """
    Search using Vertex AI Search for deployed AgentSpace environments.
    
    Retrieves access token from tool context and delegates to core search implementation.
    
    Args:
        query: The search query string
        tool_context: Tool context containing authentication and configuration
        
    Returns:
        Formatted search results with snippets and extractive segments
        
    Raises:
        ValueError: If search is not configured or configuration is invalid
        requests.exceptions.RequestException: For network errors during search
        
    Example:
        >>> result = search("machine learning", context)
        >>> print(result)
        Result 1: Introduction to ML (https://example.com/ml-intro)
          Snippet: Machine learning is a subset of artificial intelligence...
    """
    try:
        # Load settings
        settings = VertexSearchSettings()
        agent_settings = AgentSettings()
        
        # Check if search is configured
        if not settings.is_configured():
            logger.warning("Vertex AI Search is not configured")
            return "Search is not configured. Please check your Vertex AI Search settings."
        
        # Get access token from tool context
        auth_id = agent_settings.auth_id or "oauth_search-auth"
        access_token = tool_context.state.get(f"temp:{auth_id}")
        
        if not access_token:
            logger.error(f"No access token found for auth_id: {auth_id}")
            return "Authentication error: Unable to retrieve access token."
        
        # Perform the search
        return _perform_search(query, access_token, settings)
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        return f"Configuration error: {str(e)}"
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error during search: {e}")
        return f"Search failed due to network error: {str(e)}"
    except Exception as e:
        logger.error(f"Unexpected error during search: {e}")
        return f"Search failed: {str(e)}"


def search_with_oauth(
    query: str,
    tool_context: ToolContext,
    credential: AuthCredential,
) -> str:
    """
    Search using Vertex AI Search for local development with OAuth.
    
    Retrieves access token from OAuth credential and delegates to core search implementation.
    
    Args:
        query: The search query string
        tool_context: Tool context containing configuration
        credential: OAuth credentials from the authentication flow
        
    Returns:
        Formatted search results with snippets and extractive segments
        
    Raises:
        ValueError: If search is not configured or configuration is invalid
        requests.exceptions.RequestException: For network errors during search
        
    Example:
        >>> credential = AuthCredential(oauth2=OAuth2Auth(...))
        >>> result = search_with_oauth("data science", context, credential)
        >>> print(result)
        Result 1: Data Science Fundamentals (https://example.com/ds-basics)
          Snippet: Data science combines statistics, programming, and domain expertise...
    """
    try:
        # Load settings
        settings = VertexSearchSettings()
        
        # Check if search is configured
        if not settings.is_configured():
            logger.warning("Vertex AI Search is not configured")
            return "Search is not configured. Please check your Vertex AI Search settings."
        
        # Get access token from OAuth credential
        access_token = credential.oauth2.access_token
        
        if not access_token:
            logger.error("No access token found in OAuth credential")
            return "Authentication error: Unable to retrieve access token."
        
        # Perform the search
        return _perform_search(query, access_token, settings)
        
    except ValueError as e:
        logger.error(f"Configuration error: {e}")
        return f"Configuration error: {str(e)}"
    except requests.exceptions.RequestException as e:
        logger.error(f"Network error during search: {e}")
        return f"Search failed due to network error: {str(e)}"
    except Exception as e:
        logger.error(f"Unexpected error during search: {e}")
        return f"Search failed: {str(e)}"


def create_search_tool() -> FunctionTool:
    """Factory function to create a search tool instance for AgentSpace deployment."""
    return FunctionTool(search)
