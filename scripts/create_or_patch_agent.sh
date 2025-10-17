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
# CREATE OR PATCH AGENTSPACE AGENT
# =============================================================================
# This script creates an agent if it doesn't exist, or patches it if it does.
# It links the agent to the authorization resource.

set -euo pipefail  # Exit on error, undefined variables, and pipe failures

# Load environment variables
if [ -f ".env" ]; then
    source .env
    echo "✅ Loaded .env file"
else
    echo "❌ Error: .env file not found. Please copy .env.example to .env and configure it."
    exit 1
fi

# Validate required variables
required_vars=("GOOGLE_CLOUD_PROJECT" "GOOGLE_CLOUD_LOCATION" "AS_APP" "ASSISTANT_ID" "AGENT_NAME" "AGENT_DISPLAY_NAME" "AGENT_DESCRIPTION" "AGENT_VERSION" "REASONING_ENGINE")
for var in "${required_vars[@]}"; do
    if [ -z "${!var:-}" ]; then
        echo "❌ Error: Required environment variable $var is not set in .env"
        exit 1
    fi
done

# Append version to description
AGENT_DESCRIPTION_WITH_VERSION="${AGENT_DESCRIPTION} [Version: ${AGENT_VERSION}]"

# Use custom tool description if provided, otherwise use description with version
TOOL_DESCRIPTION="${AGENT_TOOL_DESCRIPTION:-${AGENT_DESCRIPTION_WITH_VERSION}}"

# Get project number from project ID
echo "🔍 Getting project number from project ID..."
GOOGLE_CLOUD_PROJECT_NUMBER=$(gcloud projects describe ${GOOGLE_CLOUD_PROJECT} --format="value(projectNumber)")
if [ -z "$GOOGLE_CLOUD_PROJECT_NUMBER" ]; then
    echo "❌ Error: Could not retrieve project number for project $GOOGLE_CLOUD_PROJECT"
    exit 1
fi

echo "🚀 Creating or patching Agentspace Agent..."
echo "   Project: $GOOGLE_CLOUD_PROJECT"
echo "   Project Number: $GOOGLE_CLOUD_PROJECT_NUMBER"
echo "   Agent Name: $AGENT_NAME"
echo "   Display Name: $AGENT_DISPLAY_NAME"
echo "   Reasoning Engine: $REASONING_ENGINE"
if [ -n "${AUTH_ID:-}" ]; then
    echo "   Auth ID: $AUTH_ID"
fi

source "$(dirname "$0")/api_config.sh"

# --- Script Body ---
AUTH_TOKEN=$(gcloud auth print-access-token)
AGENTS_API_ENDPOINT="${DISCOVERY_ENGINE_API_BASE_URL}/v1alpha/projects/${GOOGLE_CLOUD_PROJECT}/locations/global/collections/default_collection/engines/${AS_APP}/assistants/${ASSISTANT_ID}/agents"

# --- 1. Check if agent exists ---
echo "🔎 Checking for existing agent with display name: '$AGENT_DISPLAY_NAME'…"
response=$(curl -s -X GET \
  -H "Authorization: Bearer ${AUTH_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "${AGENTS_API_ENDPOINT}")

# Debug: Show the API response
echo "📋 API Response:"
echo "$response" | jq . 2>/dev/null || echo "$response"

# Check if response contains agents array
if echo "$response" | jq -e '.agents' > /dev/null 2>&1; then
    # Extract the full agent name (not just the ID)
    AGENT_NAME_FULL=$(echo "$response" | jq -r --arg NAME "$AGENT_DISPLAY_NAME" '.agents[] | select(.displayName == $NAME) | .name')
    AGENT_ID=$(echo "$AGENT_NAME_FULL" | rev | cut -d'/' -f1 | rev)
else
    echo "⚠️  No agents array in response. This might be the first agent or an API error."
    AGENT_NAME_FULL=""
    AGENT_ID=""
fi

# Check if OAuth is configured
OAUTH_CONFIGURED="false"
if [ -n "${OAUTH_CLIENT_ID:-}" ] && [ "${OAUTH_CLIENT_ID}" != "your-oauth-client-id" ]; then
    OAUTH_CONFIGURED="true"
fi

# Build authorization JSON if configured
if [ "$OAUTH_CONFIGURED" = "true" ]; then
    AUTH_JSON="\"authorizations\": [ \"projects/${GOOGLE_CLOUD_PROJECT_NUMBER}/locations/global/authorizations/${AUTH_ID}\" ],"
else
    AUTH_JSON=""
fi

# Build icon URL JSON if provided
if [ -n "${AGENT_ICON_URL:-}" ]; then
    ICON_JSON="\"iconUrl\": \"${AGENT_ICON_URL}\","
else
    ICON_JSON=""
fi

# --- 2. Create or Patch ---
if [ -n "$AGENT_ID" ] && [ "$AGENT_ID" != "null" ]; then
    # --- Agent exists, so PATCH it ---
    echo "✅ Agent found with ID: $AGENT_ID. Patching agent…"
    # Use the full agent name from the API response
    API_ENDPOINT="${DISCOVERY_ENGINE_API_BASE_URL}/v1alpha/${AGENT_NAME_FULL}"
    HTTP_METHOD="PATCH"
else
    # --- Agent does not exist, so CREATE it ---
    echo "ℹ️ No existing agent found. Creating a new agent…"
    API_ENDPOINT="${AGENTS_API_ENDPOINT}"
    HTTP_METHOD="POST"
fi

# Build JSON payload (same for both PATCH and POST)
JSON_PAYLOAD=$(cat <<EOF
{
  "displayName": "${AGENT_DISPLAY_NAME}",
  "description": "${AGENT_DESCRIPTION_WITH_VERSION}",
  ${ICON_JSON}
  "adk_agent_definition": {
    "provisioned_reasoning_engine": { "reasoning_engine": "${REASONING_ENGINE}" },
    ${AUTH_JSON}
    "tool_settings": {
      "tool_description": "${TOOL_DESCRIPTION}"
    }
  }
}
EOF
)

# --- 3. Make the API call ---
echo "📡 Making API request to ${HTTP_METHOD} agent…"
response=$(curl -s -w "\n%{http_code}" -X ${HTTP_METHOD} \
  -H "Authorization: Bearer ${AUTH_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "${API_ENDPOINT}" \
  -d "${JSON_PAYLOAD}")

# Extract response body and status code
http_code=$(echo "$response" | tail -n1)
response_body=$(echo "$response" | sed '$d')

echo "📋 Response:"
echo "$response_body" | jq . 2>/dev/null || echo "$response_body"

if [ "$http_code" -eq 200 ] || [ "$http_code" -eq 201 ]; then
    echo "✅ Agent ${HTTP_METHOD} operation successful!"
else
    echo "❌ Failed to ${HTTP_METHOD} agent (HTTP $http_code)"
    echo "   Check your configuration and try again"
    exit 1
fi
