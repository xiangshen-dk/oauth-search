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

#!/usr/bin/env python3
"""
Deploy ADK Agent Template to Vertex AI Agent Engine

This script deploys the agent to Google Cloud's Vertex AI Agent Engine.
It is the first step in the deployment process and will output the reasoning engine URI.
"""

import argparse
import copy
import logging
import os
import sys
import tomllib
from pathlib import Path

# Add the project root to Python path
sys.path.insert(0, str(Path(__file__).parent))

# CRITICAL: Load environment variables BEFORE importing the agent
# This ensures the agent has access to all required environment variables during creation
from dotenv import load_dotenv
load_dotenv(".env")

# Set Agent Engine ID BEFORE importing the agent so it's available during agent creation
# Note: The Agent Engine runtime will also set this variable when the agent runs,
# but we need it here during the build/deployment phase so the agent is created with the correct tools
os.environ["GOOGLE_CLOUD_AGENT_ENGINE_ID"] = "deployment"

import vertexai  # noqa: E402
from google.cloud import aiplatform  # noqa: E402
from vertexai import agent_engines  # noqa: E402

from oauth_search.agent import root_agent  # noqa: E402

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Store environment variables globally
_env_vars = {}


def get_environment_variables(env_file: str | None = None) -> dict[str, str]:
    """Load and return environment variables from .env file"""
    global _env_vars
    
    if not _env_vars:
        dotenv_path = Path(env_file) if env_file else Path(".env")
        if dotenv_path.exists():
            load_dotenv(dotenv_path)
            
            with open(dotenv_path) as f:
                for line in f:
                    line = line.strip()
                    if line and not line.startswith('#') and '=' in line:
                        key = line.split('=', 1)[0].strip()
                        if key != "REASONING_ENGINE":  # Exclude special variables
                            if value := os.environ.get(key):
                                _env_vars[key] = value
        
        # Ensure required variables are loaded even if not in .env
        required_vars = ["GOOGLE_CLOUD_PROJECT", "GOOGLE_CLOUD_LOCATION", "GOOGLE_GENAI_USE_VERTEXAI"]
        for key in required_vars:
            if key not in _env_vars and (value := os.environ.get(key)):
                _env_vars[key] = value

        logger.info(f"Loaded environment variables: {list(_env_vars.keys())}")
    
    return _env_vars


def load_environment_variables(env_file: str | None = None) -> None:
    """Load environment variables and validate required ones"""
    get_environment_variables(env_file)

    required_vars = [
        "GOOGLE_CLOUD_PROJECT",
        "GOOGLE_CLOUD_LOCATION",
    ]

    missing_vars = [var for var in required_vars if not os.getenv(var)]
    if missing_vars:
        logger.error(f"Missing required environment variables: {', '.join(missing_vars)}")
        sys.exit(1)


def get_package_requirements() -> list[str]:
    """Load package requirements from pyproject.toml"""
    try:
        pyproject_path = Path(__file__).parent / "pyproject.toml"
        with open(pyproject_path, "rb") as f:
            pyproject_data = tomllib.load(f)
        return pyproject_data["project"]["dependencies"]
    except Exception as e:
        logger.warning(f"Could not read dependencies from pyproject.toml: {e}")
        logger.warning("Using fallback dependencies list")
        # Fallback to a minimal set of dependencies
        return [
            "cloudpickle>=3.1.1",
            "google-adk>=1.16.0",
            "google-cloud-aiplatform[adk,agent-engines]>=1.120.0",
            "httpx>=0.28.1",
            "pydantic>=2.12.1",
            "pydantic-settings>=2.11.0",
            "python-dotenv>=1.1.1",
        ]


def get_extra_packages() -> list[str]:
    """Define additional local packages to include"""
    return ["oauth_search"]


from vertexai.preview import reasoning_engines  # noqa: E402


def deploy_agent(
    project_id: str,
    location: str,
    staging_bucket: str | None = None,
    display_name: str | None = None,
) -> reasoning_engines.ReasoningEngine:
    """Deploy the agent to Vertex AI Agent Engine"""
    if not staging_bucket:
        staging_bucket = f"gs://{project_id}-agent-staging"
    
    aiplatform.init(project=project_id, location=location, staging_bucket=staging_bucket)
    vertexai.init(project=project_id, location=location, staging_bucket=staging_bucket)
    
    requirements = get_package_requirements()
    extra_packages = get_extra_packages()
    
    if not display_name:
        display_name = os.getenv(
            "AGENT_DISPLAY_NAME", os.getenv("AGENT_NAME", "ADK Agent Template")
        )
    
    logger.info(
        f"Deploying agent '{display_name}' to project '{project_id}' "
        f"in location '{location}'"
    )
    
    from vertexai.preview import reasoning_engines

    # Get all environment variables
    env_vars = get_environment_variables()
    
    # Use the root_agent directly, following the working example pattern
    app = reasoning_engines.AdkApp(
        agent=root_agent,  # Use the imported root_agent
        enable_tracing=True,
        env_vars=env_vars,  # Pass all env vars to AdkApp
    )
    
    # CRUCIAL: Call set_up() before deployment to prepare the app
    app.set_up()

    # Create a copy of env_vars and remove special variables for deployment
    deployment_env_vars = copy.deepcopy(env_vars)
    # Remove these as they're set by the runtime
    deployment_env_vars.pop("GOOGLE_CLOUD_PROJECT", None)
    deployment_env_vars.pop("GOOGLE_CLOUD_LOCATION", None)
    deployment_env_vars.pop("GOOGLE_GENAI_USE_VERTEXAI", None)

    # The GOOGLE_CLOUD_AGENT_ENGINE_ID is set by the runtime, so we don't need to add it here

    # Append version to description
    agent_description = os.getenv("AGENT_DESCRIPTION", "A template for building Google ADK agents.")
    agent_version = os.getenv("AGENT_VERSION", "0.1.0")
    description_with_version = f"{agent_description} [Version: {agent_version}]"

    # Deploy with proper parameters based on the working example
    # Note: requirements are read from pyproject.toml
    remote_agent = agent_engines.create(
        agent_engine=app,  # Use agent_engine parameter name
        requirements=requirements,
        extra_packages=extra_packages,
        env_vars=deployment_env_vars,  # Pass filtered env vars
        display_name=display_name,
        description=description_with_version,
    )
    
    return remote_agent


def main():
    """Main function to handle command line arguments and deploy the agent"""
    parser = argparse.ArgumentParser(
        description="Deploy ADK Agent Template to Vertex AI Agent Engine"
    )
    parser.add_argument("--project-id", default=os.getenv("GOOGLE_CLOUD_PROJECT"))
    parser.add_argument("--location", default=os.getenv("GOOGLE_CLOUD_LOCATION", "us-central1"))
    parser.add_argument("--staging-bucket", default=None)
    parser.add_argument("--display-name", default=None)
    parser.add_argument("--env-file", default=None)
    args = parser.parse_args()

    load_environment_variables(args.env_file)

    if not args.project_id:
        logger.error("Project ID is required.")
        sys.exit(1)

    try:
        remote_agent = deploy_agent(
            project_id=args.project_id,
            location=args.location,
            staging_bucket=args.staging_bucket,
            display_name=args.display_name,
        )
        # Print the resource name to stdout so it can be captured
        print(remote_agent.resource_name)
        
    except Exception as e:
        logger.error(f"Deployment failed: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()
