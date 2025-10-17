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

from oauth_search.agent import root_agent
from oauth_search.settings import AgentSettings
from oauth_search.tool import create_placeholder_tool


def test_create_agent():
    """Test that the agent can be created."""
    # Test that root_agent is created successfully
    assert root_agent is not None
    assert hasattr(root_agent, 'name')
    assert hasattr(root_agent, 'model')


def test_agent_settings():
    """Test that the agent settings can be loaded."""
    settings = AgentSettings()
    assert settings.agent_name == "oauth_search"


def test_create_placeholder_tool():
    """Test that the placeholder tool can be created."""
    tool = create_placeholder_tool()
    assert tool is not None
