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
# DELETE AUTHORIZATION SCRIPT
# =============================================================================
# This script deletes an OAuth 2.0 authorization.
# Usage: ./delete_authorization.sh [AUTH_ID]
#   If AUTH_ID is not provided, it will use the AUTH_ID from .env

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

# Get AUTH_ID from parameter or .env
if [ $# -eq 1 ]; then
    TARGET_AUTH_ID="$1"
    echo "📌 Using AUTH_ID from parameter: $TARGET_AUTH_ID"
else
    if [ -z "${AUTH_ID:-}" ]; then
        echo "❌ Error: AUTH_ID not provided as parameter and not set in .env"
        echo "Usage: $0 [AUTH_ID]"
        exit 1
    fi
    TARGET_AUTH_ID="$AUTH_ID"
    echo "📌 Using AUTH_ID from .env: $TARGET_AUTH_ID"
fi

echo ""
echo "🗑️  Authorization Deletion"
echo "   Project: $GOOGLE_CLOUD_PROJECT"
echo "   Auth ID: $TARGET_AUTH_ID"
echo ""

# Confirm with user
read -p "⚠️  Are you sure you want to delete this authorization? (yes/no): " -r
if [[ ! $REPLY =~ ^[Yy]es$ ]]; then
    echo "❌ Deletion cancelled."
    exit 0
fi

echo ""
echo "Deleting authorization..."

AUTH_TOKEN=$(gcloud auth print-access-token)

response=$(curl -s -w "\n%{http_code}" -X DELETE \
  -H "Authorization: Bearer ${AUTH_TOKEN}" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "https://discoveryengine.googleapis.com/v1alpha/projects/${GOOGLE_CLOUD_PROJECT}/locations/global/authorizations/${TARGET_AUTH_ID}")

http_code=$(echo "$response" | tail -n1)
response_body=$(echo "$response" | sed '$d')

if [ "$http_code" -eq 200 ] || [ "$http_code" -eq 204 ]; then
    echo "✅ Authorization '$TARGET_AUTH_ID' deleted successfully!"
else
    echo "❌ Failed to delete authorization (HTTP $http_code)"
    echo "Response:"
    echo "$response_body" | jq . 2>/dev/null || echo "$response_body"
    exit 1
fi
