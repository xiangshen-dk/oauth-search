#!/bin/bash

# =============================================================================
# LIST REGISTERED AGENTS
# =============================================================================
# This script lists all agents registered for the current REASONING_ENGINE
# specified in the .env file.
#
# Usage:
#   ./list_agents.sh       # Normal output (name, displayName, description, reasoningEngine)
#   ./list_agents.sh -v    # Verbose output (full JSON for each agent)

set -euo pipefail  # Exit on error, undefined variables, and pipe failures

# Parse command line arguments
VERBOSE=false
while getopts "v" opt; do
    case $opt in
        v)
            VERBOSE=true
            ;;
        \?)
            echo "Usage: $0 [-v]"
            echo "  -v    Verbose mode (show full agent JSON)"
            exit 1
            ;;
    esac
done

# Load environment variables
if [ -f ".env" ]; then
    source .env
    echo "✅ Loaded .env file"
else
    echo "❌ Error: .env file not found. Please copy .env.example to .env and configure it."
    exit 1
fi

# Validate required variables
required_vars=("GOOGLE_CLOUD_PROJECT" "GOOGLE_CLOUD_LOCATION" "AS_APP" "ASSISTANT_ID" "REASONING_ENGINE")
for var in "${required_vars[@]}"; do
    if [ -z "${!var:-}" ]; then
        echo "❌ Error: Required environment variable $var is not set in .env"
        exit 1
    fi
done

echo "🔍 Listing agents for Reasoning Engine: $REASONING_ENGINE"
echo "   Project: $GOOGLE_CLOUD_PROJECT"
echo "   Location: $GOOGLE_CLOUD_LOCATION"
echo "   App: $AS_APP"
echo "   Assistant: $ASSISTANT_ID"
echo ""

source "$(dirname "$0")/api_config.sh"

# Get authentication token
AUTH_TOKEN=$(gcloud auth print-access-token)
AGENTS_API_ENDPOINT="${DISCOVERY_ENGINE_API_BASE_URL}/v1alpha/projects/${GOOGLE_CLOUD_PROJECT}/locations/global/collections/default_collection/engines/${AS_APP}/assistants/${ASSISTANT_ID}/agents"

# Fetch all agents
echo "📡 Fetching agents from Agentspace..."
response=$(curl -s -X GET \
  -H "Authorization: Bearer ${AUTH_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "${AGENTS_API_ENDPOINT}")

# Check if the response contains agents
agent_count=$(echo "$response" | jq -r '.agents // [] | length')

if [ "$agent_count" -eq 0 ]; then
    echo "ℹ️  No agents found."
    exit 0
fi

echo "📋 Found $agent_count agent(s):"
echo ""

if [ "$VERBOSE" = true ]; then
    # Verbose mode: show full JSON for each agent
    echo "$response" | jq -r --arg RE "$REASONING_ENGINE" '
      .agents[] |
      if .adkAgentDefinition.provisionedReasoningEngine.reasoningEngine == $RE then
        "✅ \(.displayName) (CURRENT)\n" + (. | tojson)
      else
        "   \(.displayName)\n" + (. | tojson)
      end
    ' | while IFS= read -r line; do
        if [[ "$line" == "✅"* ]] || [[ "$line" == "   "* ]]; then
            echo "$line"
        else
            echo "$line" | jq '.'
            echo ""
        fi
    done
else
    # Normal mode: show summary information
    echo "$response" | jq -r --arg RE "$REASONING_ENGINE" '
      .agents[] |
      {
        name: .name,
        displayName: .displayName,
        description: .description,
        reasoningEngine: .adkAgentDefinition.provisionedReasoningEngine.reasoningEngine,
        matchesCurrent: (.adkAgentDefinition.provisionedReasoningEngine.reasoningEngine == $RE)
      } |
      if .matchesCurrent then
        "✅ \(.displayName) (CURRENT)\n   Agent ID: \(.name | split("/") | last)\n   Description: \(.description)\n   Reasoning Engine: \(.reasoningEngine)\n"
      else
        "   \(.displayName)\n   Agent ID: \(.name | split("/") | last)\n   Description: \(.description)\n   Reasoning Engine: \(.reasoningEngine)\n"
      end
    '
fi
