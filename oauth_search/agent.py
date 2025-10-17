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


import os
from dotenv import load_dotenv
from fastapi.openapi.models import OAuth2
from fastapi.openapi.models import OAuthFlowAuthorizationCode
from fastapi.openapi.models import OAuthFlows

from google.adk import Agent
from google.adk.auth.auth_credential import AuthCredential
from google.adk.auth.auth_credential import AuthCredentialTypes
from google.adk.auth.auth_credential import OAuth2Auth
from google.adk.auth.auth_tool import AuthConfig
from google.adk.tools.authenticated_function_tool import AuthenticatedFunctionTool

from .logging_config import get_logger
from .prompts import load_global_instruction, load_instruction
from .settings import AgentSettings, VertexSearchSettings
from .search_tool import create_search_tool, search_with_oauth
from .tool import create_placeholder_tool

# Load environment variables
load_dotenv()

logger = get_logger(__name__)


# Create root_agent for Google ADK framework compatibility
try:
    from pydantic import ValidationError
    
    agent_settings = AgentSettings()
    vertex_search_settings = VertexSearchSettings()
    
    # Get OAuth credentials from environment
    oauth_client_id = os.getenv("OAUTH_CLIENT_ID")
    oauth_client_secret = os.getenv("OAUTH_CLIENT_SECRET")
    oauth_scopes = os.getenv("OAUTH_SCOPES", "https://www.googleapis.com/auth/cloud-platform")
    
    # Parse scopes (space-separated string to list)
    scopes_list = oauth_scopes.strip('"').split()
    scopes_dict = {scope: "" for scope in scopes_list}
    
    # Build tools list
    tools = []
    
    # Determine the environment by checking for the Agent Engine ID
    agent_engine_id = os.getenv("GOOGLE_CLOUD_AGENT_ENGINE_ID")

    if agent_engine_id:
        logger.info(f"Agent Engine environment detected (GOOGLE_CLOUD_AGENT_ENGINE_ID={agent_engine_id}).")
        if vertex_search_settings.is_configured():
            # Use the standard FunctionTool for deployed environments
            search_tool = create_search_tool()
            tools.append(search_tool)
            logger.info("Standard search tool added for Agent Engine deployment.")
        else:
            logger.info("Vertex AI Search not configured, skipping search tool.")
    else:
        logger.info("Local development environment detected.")
        if vertex_search_settings.is_configured() and oauth_client_id and oauth_client_secret:
            # Use the AuthenticatedFunctionTool for local OAuth flow
            oauth_search_tool = AuthenticatedFunctionTool(
                func=search_with_oauth,
                auth_config=AuthConfig(
                    auth_scheme=OAuth2(
                        flows=OAuthFlows(
                            authorizationCode=OAuthFlowAuthorizationCode(
                                authorizationUrl=os.getenv(
                                    "OAUTH_AUTH_URI",
                                    "https://accounts.google.com/o/oauth2/v2/auth"
                                ),
                                tokenUrl=os.getenv(
                                    "OAUTH_TOKEN_URI",
                                    "https://oauth2.googleapis.com/token"
                                ),
                                scopes=scopes_dict,
                            )
                        )
                    ),
                    raw_auth_credential=AuthCredential(
                        auth_type=AuthCredentialTypes.OAUTH2,
                        oauth2=OAuth2Auth(
                            client_id=oauth_client_id,
                            client_secret=oauth_client_secret,
                        ),
                    ),
                ),
            )
            tools.append(oauth_search_tool)
            logger.info("OAuth-enabled search tool added for local testing.")
        elif vertex_search_settings.is_configured():
            logger.warning("Search is configured, but OAuth credentials are missing for local testing.")
        else:
            logger.info("Vertex AI Search not configured, skipping search tool.")
    
    # Add placeholder tool
    placeholder_tool = create_placeholder_tool()
    tools.append(placeholder_tool)
    
    # Load prompts from files
    global_instruction = load_global_instruction(agent_settings.agent_version)
    instruction = load_instruction()
    
    root_agent = Agent(
        name=agent_settings.agent_name,
        model=agent_settings.model,
        description=(
            f"{agent_settings.agent_description} "
            f"(Version: {agent_settings.agent_version})"
        ),
        global_instruction=global_instruction,
        instruction=instruction,
        tools=tools
    )
    
    logger.info(f"Root agent created successfully with {len(tools)} tool(s)")

except ValidationError as e:
    logger.error(f"Configuration validation error: {e}")
    logger.warning("Creating minimal fallback agent due to invalid configuration")
    
    root_agent = Agent(
        name="Agent_Unconfigured",
        model="gemini-2.5-flash",
        description="Agent awaiting valid configuration",
        instruction=(
            f"I am an agent but my configuration is invalid. "
            f"Validation error: {str(e)}. "
            "Please check your environment variables and settings."
        )
    )

except FileNotFoundError as e:
    logger.error(f"Required file not found: {e}")
    logger.warning("Creating minimal fallback agent due to missing files")
    
    root_agent = Agent(
        name="Agent_Unconfigured",
        model="gemini-2.5-flash",
        description="Agent awaiting required files",
        instruction=(
            f"I am an agent but required files are missing. "
            f"Missing file: {str(e)}. "
            "Please ensure all prompt files are present."
        )
    )

except Exception as e:
    logger.error(f"Unexpected error creating agent: {type(e).__name__}: {str(e)}")
    logger.warning("Creating minimal fallback agent due to unexpected error")
    
    root_agent = Agent(
        name="Agent_Unconfigured",
        model="gemini-2.5-flash",
        description="Agent encountered an error during initialization",
        instruction=(
            f"I am an agent but encountered an error during initialization. "
            f"Error: {type(e).__name__}: {str(e)}. "
            "Please check the logs for more details."
        )
    )
