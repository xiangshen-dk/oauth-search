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

"""
Centralized logging configuration for the agent.
Uses the Google Cloud Logging SDK directly when in a deployed environment.
"""

import logging
import os
import sys
import threading

_LOCK = threading.Lock()
_CLOUD_LOGGER_CLIENT = None
_AGENT_NAME = None

def get_agent_name():
    """Gets and caches the agent name from settings."""
    global _AGENT_NAME
    if _AGENT_NAME is None:
        try:
            from .settings import AgentSettings
            _AGENT_NAME = AgentSettings().agent_name
        except Exception:
            _AGENT_NAME = "oauth_search" # Fallback
    return _AGENT_NAME

def setup_logging():
    """
    Configures the logging system.
    
    This function is the single point of entry for setting up logging.
    It configures a fallback console logger and attempts to configure
    a global Cloud Logging client if in a deployed environment.
    """
    global _CLOUD_LOGGER_CLIENT
    with _LOCK:
        # Configure root logger for console fallback
        log_level = os.getenv('LOG_LEVEL', 'INFO').upper()
        level = getattr(logging, log_level, logging.INFO)
        
        root_logger = logging.getLogger()
        if not root_logger.hasHandlers():
            handler = logging.StreamHandler(sys.stdout)
            formatter = logging.Formatter(
                fmt='%(asctime)s - %(levelname)s - %(name)s - %(message)s',
                datefmt='%Y-%m-%d %H:%M:%S'
            )
            handler.setFormatter(formatter)
            root_logger.addHandler(handler)
            root_logger.setLevel(level)

        # Set levels for noisy libraries
        logging.getLogger("httpx").setLevel(logging.WARNING)
        logging.getLogger("httpcore").setLevel(logging.WARNING)
        logging.getLogger("urllib3").setLevel(logging.WARNING)

        # Attempt to configure Cloud Logging client
        agent_engine_id = os.getenv("GOOGLE_CLOUD_AGENT_ENGINE_ID")
        if agent_engine_id:
            try:
                from google.cloud.logging import Client
                
                project_id = os.getenv("GOOGLE_CLOUD_PROJECT")
                if project_id:
                    client = Client(project=project_id)
                    agent_name = get_agent_name()
                    log_name = f"{agent_name}_cloud_log"
                    _CLOUD_LOGGER_CLIENT = client.logger(log_name)
                    print(f"Cloud Logging client configured for log: {log_name}")
                else:
                    print("GOOGLE_CLOUD_PROJECT not set. Cannot configure Cloud Logging.")

            except (ImportError, Exception) as e:
                print(f"Cloud Logging client setup failed: {e}.")

class SdkLogger:
    """
    A logger that uses the Google Cloud Logging SDK directly when available,
    falling back to the standard Python logger.
    """
    def __init__(self, name: str):
        self.name = name
        self._fallback_logger = logging.getLogger(name)

    def _log(self, severity: str, message: str, **kwargs):
        if _CLOUD_LOGGER_CLIENT:
            agent_name = get_agent_name()
            prefix = f"###{agent_name}###"
            
            payload = {
                "message": message if message.startswith(prefix) else f"{prefix} {message}",
                "logger_name": self.name,
                **kwargs
            }
            _CLOUD_LOGGER_CLIENT.log_struct(payload, severity=severity)
        else:
            # Use the standard logger if cloud client is not available
            log_method = getattr(self._fallback_logger, severity.lower())
            log_method(message)

    def info(self, message: str, **kwargs):
        self._log("INFO", message, **kwargs)

    def warning(self, message: str, **kwargs):
        self._log("WARNING", message, **kwargs)

    def error(self, message: str, **kwargs):
        self._log("ERROR", message, **kwargs)
    
    def debug(self, message: str, **kwargs):
        self._log("DEBUG", message, **kwargs)

def get_logger(name: str) -> SdkLogger:
    """Get an instance of our SDK-aware logger."""
    return SdkLogger(name)

# Initialize logging system when this module is imported
setup_logging()
