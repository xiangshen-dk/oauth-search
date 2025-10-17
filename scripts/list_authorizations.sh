#!/bin/bash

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

# =============================================================================
# LIST AUTHORIZATIONS SCRIPT
# =============================================================================
# This script lists all OAuth 2.0 authorizations in the project.

set -euo pipefail

# Load environment variables
if [ -f ".env" ]; then
    set -a
    source .env
    set +a
    echo "✅ Loaded .env file"
else
    echo "❌ Error: .env file not found."
    exit 1
fi

# Validate required variables
if [ -z "${GOOGLE_CLOUD_PROJECT:-}" ]; then
    echo "❌ Error: GOOGLE_CLOUD_PROJECT is not set in .env"
    exit 1
fi

echo "📋 Listing Authorizations..."
echo "   Project: $GOOGLE_CLOUD_PROJECT"
echo ""

AUTH_TOKEN=$(gcloud auth print-access-token)

response=$(curl -s -w "\n%{http_code}" -X GET \
  -H "Authorization: Bearer ${AUTH_TOKEN}" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${GOOGLE_CLOUD_PROJECT}/locations/global/authorizations")

http_code=$(echo "$response" | tail -n1)
response_body=$(echo "$response" | sed '$d')

if [ "$http_code" -eq 200 ]; then
    echo "Authorizations:"
    echo "$response_body" | jq . 2>/dev/null || echo "$response_body"
else
    echo "❌ Failed to list authorizations (HTTP $http_code)"
    echo "$response_body" | jq . 2>/dev/null || echo "$response_body"
    exit 1
fi
