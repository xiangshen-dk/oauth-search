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
# CREATE AUTHORIZATION SCRIPT
# =============================================================================
# This script creates an OAuth 2.0 authorization for the agent.

set -euo pipefail  # Exit on error, undefined variables, and pipe failures

# Load environment variables
if [ -f ".env" ]; then
    set -a
    source .env
    set +a
    echo "✅ Loaded .env file"
else
    echo "❌ Error: .env file not found. Please copy .env.example to .env and configure it."
    exit 1
fi

# Check if OAuth is configured - skip if not
if [ -z "${OAUTH_CLIENT_ID:-}" ] || [ "${OAUTH_CLIENT_ID}" = "your-oauth-client-id" ]; then
    echo "ℹ️  OAuth not configured. Skipping authorization creation."
    echo "   If you need OAuth, configure OAUTH_* variables in .env"
    exit 0
fi

# Validate required variables
required_vars=("GOOGLE_CLOUD_PROJECT" "AUTH_ID" "OAUTH_CLIENT_ID" "OAUTH_CLIENT_SECRET" "OAUTH_TOKEN_URI" "OAUTH_AUTH_URI" "OAUTH_SCOPES")
for var in "${required_vars[@]}"; do
    if [ -z "${!var:-}" ]; then
        echo "❌ Error: Required environment variable $var is not set in .env"
        exit 1
    fi
done

echo "🚀 Creating Agentspace Authorization..."
echo "   Project: $GOOGLE_CLOUD_PROJECT"
echo "   Auth ID: $AUTH_ID"

source "$(dirname "$0")/api_config.sh"

# --- Script Body ---
AUTH_TOKEN=$(gcloud auth print-access-token)

# Assemble the full authorization URI with scopes and parameters
# Convert space-separated scopes to + separated format for URL
SCOPES_ENCODED=$(echo "$OAUTH_SCOPES" | sed 's/ /+/g')
FULL_AUTH_URI="${OAUTH_AUTH_URI}?&scope=${SCOPES_ENCODED}&include_granted_scopes=true&response_type=code&access_type=offline&prompt=consent"

# Create the JSON payload
JSON_PAYLOAD=$(cat <<EOF
{
  "serverSideOauth2": {
    "clientId": "${OAUTH_CLIENT_ID}",
    "clientSecret": "${OAUTH_CLIENT_SECRET}",
    "authorizationUri": "${FULL_AUTH_URI}",
    "tokenUri": "${OAUTH_TOKEN_URI}"
  }
}
EOF
)

echo "📡 Making API request to create authorization..."
response=$(curl -s -w "\n%{http_code}" -X POST \
     -H "Authorization: Bearer ${AUTH_TOKEN}" \
     -H "Content-Type: application/json" \
     -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
     "${DISCOVERY_ENGINE_API_BASE_URL}/v1alpha/projects/${GOOGLE_CLOUD_PROJECT}/locations/global/authorizations?authorizationId=${AUTH_ID}" \
     -d "${JSON_PAYLOAD}")


# Extract response body and status code
http_code=$(echo "$response" | tail -n1)
response_body=$(echo "$response" | sed '$d')

echo "📋 Response:"
echo "$response_body" | jq . 2>/dev/null || echo "$response_body"

if [ "$http_code" -eq 200 ] || [ "$http_code" -eq 201 ]; then
    echo "✅ Authorization '$AUTH_ID' created successfully!"
else
    echo "❌ Failed to create authorization (HTTP $http_code)"
    echo "   Check your configuration and try again"
    exit 1
fi
