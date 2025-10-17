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
from typing import Optional

from pydantic import ConfigDict, Field, field_validator, model_validator
from pydantic_settings import BaseSettings


class AgentSettings(BaseSettings):
    """Agent configuration settings."""

    model_config = ConfigDict(
        env_prefix="AGENT_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    agent_name: str = Field(
        default="oauth_search",
        description="Display name for the agent (must be a valid identifier)"
    )
    agent_description: str = Field(
        default="An ADK agent with Vertex AI search",
        description="Agent description"
    )
    model: str = Field(
        default="gemini-2.5-flash",
        description="Google AI model to use"
    )

    auth_id: str | None = Field(
        default=None,
        description="The ID of the GCP Authorization resource to use for authentication.",
        alias="AUTH_ID"  # Read from AUTH_ID env var directly, bypassing AGENT_ prefix
    )

    agent_version: str = Field(
        default="0.1.0",
        description="The version of the agent.",
        validation_alias="VERSION"  # Reads from AGENT_VERSION (with AGENT_ prefix)
    )

    # Cloud Logging configuration
    project_id: str = Field(
        default="",
        description="GCP Project ID for Cloud Logging",
        alias="GOOGLE_CLOUD_PROJECT"
    )
    
    location: str = Field(
        default="us-central1",
        description="GCP location for the agent",
        alias="GOOGLE_CLOUD_LOCATION"
    )
    
    log_name: str = Field(
        default="agent_log",
        description="Log name/ID in Cloud Logging"
    )

    @field_validator('agent_name')
    @classmethod
    def sanitize_agent_name(cls, v: str) -> str:
        """Convert agent name to valid Python identifier by replacing hyphens with underscores."""
        return v.replace('-', '_')


class VertexSearchSettings(BaseSettings):
    """Vertex AI Search configuration settings."""
    
    model_config = ConfigDict(
        env_prefix="VERTEX_SEARCH_",
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    project_id: Optional[str] = Field(
        default=None,
        description="Google Cloud project ID",
        validate_default=True
    )
    location: str = Field(
        default="global",
        description="Location of the search engine (e.g., 'global', 'us-central1')"
    )
    collection_name: str = Field(
        default="default_collection",
        description="Collection name for the search engine"
    )
    engine_id: Optional[str] = Field(
        default=None,
        description="Vertex AI Search engine ID (just the engine ID, not the full path)"
    )
    enabled: bool = Field(
        default=True,
        description="Enable Vertex AI Search for read operations"
    )
    base_url: str = Field(
        default="https://discoveryengine.googleapis.com",
        description="Base URL for Discovery Engine API"
    )
    api_version: str = Field(
        default="v1alpha",
        description="API version to use for Discovery Engine"
    )
    
    @field_validator('project_id', mode='before')
    @classmethod
    def load_project_id_from_env(cls, v: Optional[str]) -> Optional[str]:
        """Load project_id from environment if not provided."""
        if v is None or v == "":
            return os.getenv("GOOGLE_CLOUD_PROJECT")
        return v
    
    @model_validator(mode='after')
    def validate_search_config(self) -> 'VertexSearchSettings':
        """
        Validate that the search configuration is complete when enabled.
        
        Raises:
            ValueError: If search is enabled but required configuration is missing.
        """
        # Only validate if search is explicitly enabled AND engine_id is provided
        # This allows the agent to start even if search is not fully configured
        if self.enabled and self.engine_id:
            if not self.project_id:
                raise ValueError(
                    "project_id is required when Vertex AI Search is enabled with an engine_id. "
                    "Either set GOOGLE_CLOUD_PROJECT or VERTEX_SEARCH_PROJECT_ID in your .env file"
                )
            
            # Validate location format
            if self.location and not self.location.replace('-', '').replace('_', '').isalnum():
                raise ValueError(
                    f"Invalid location format: {self.location}. "
                    "Location should be like 'global' or 'us-central1'"
                )
            
            # Validate API version
            valid_api_versions = ['v1', 'v1alpha', 'v1beta']
            if self.api_version not in valid_api_versions:
                raise ValueError(
                    f"Invalid API version: {self.api_version}. "
                    f"Must be one of: {', '.join(valid_api_versions)}"
                )
        
        return self
    
    def get_search_engine_path(self) -> Optional[str]:
        """Get the full search engine path."""
        if not self.engine_id or not self.project_id:
            return None
        
        return (
            f"projects/{self.project_id}/"
            f"locations/{self.location}/"
            f"collections/{self.collection_name}/"
            f"engines/{self.engine_id}"
        )
    
    def is_configured(self) -> bool:
        """Check if Vertex AI Search is properly configured."""
        return bool(self.enabled and self.project_id and self.engine_id)
