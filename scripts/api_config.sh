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

#!/bin/bash

# =============================================================================
# API CONFIGURATION
# =============================================================================
# This script stores the API base URLs as environment variables.

export DISCOVERY_ENGINE_API_BASE_URL="https://discoveryengine.googleapis.com"
export VERTEX_API_BASE_URL="https://${GOOGLE_CLOUD_LOCATION}-aiplatform.googleapis.com"
