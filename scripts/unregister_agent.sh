#!/bin/bash

# =============================================================================
# UNREGISTER AGENT
# =============================================================================
# This script unregisters (deletes) an agent from Agentspace.
# Usage: ./scripts/unregister_agent.sh [reasoning_engine_uri]
#   - If reasoning_engine_uri is provided, it will list agents for that engine
#   - If not provided, it will use REASONING_ENGINE from .env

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
required_vars=("GOOGLE_CLOUD_PROJECT" "GOOGLE_CLOUD_LOCATION" "AS_APP" "ASSISTANT_ID")
for var in "${required_vars[@]}"; do
    if [ -z "${!var:-}" ]; then
        echo "❌ Error: Required environment variable $var is not set in .env"
        exit 1
    fi
done

# Determine which reasoning engine to use
if [ $# -eq 1 ]; then
    TARGET_REASONING_ENGINE="$1"
    echo "🎯 Using reasoning engine from argument: $TARGET_REASONING_ENGINE"
else
    if [ -z "${REASONING_ENGINE:-}" ]; then
        echo "❌ Error: REASONING_ENGINE is not set in .env and no argument provided"
        exit 1
    fi
    TARGET_REASONING_ENGINE="$REASONING_ENGINE"
    echo "🎯 Using reasoning engine from .env: $TARGET_REASONING_ENGINE"
fi

echo "   Project: $GOOGLE_CLOUD_PROJECT"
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

# Filter agents that match the target REASONING_ENGINE
matching_agents=$(echo "$response" | jq -r --arg RE "$TARGET_REASONING_ENGINE" '
  [.agents[] | select(.adkAgentDefinition.provisionedReasoningEngine.reasoningEngine == $RE)]
')

matching_count=$(echo "$matching_agents" | jq -r 'length')

if [ "$matching_count" -eq 0 ]; then
    echo "ℹ️  No agents found for Reasoning Engine: $TARGET_REASONING_ENGINE"
    exit 0
fi

echo "📋 Found $matching_count agent(s) for this Reasoning Engine:"
echo ""

# Display matching agents with numbers
echo "$matching_agents" | jq -r 'to_entries[] | 
  "\(.key + 1). \(.value.displayName)\n   Agent ID: \(.value.name | split("/") | last)\n   Description: \(.value.description)\n"'

# Prompt user to select an agent
echo "Enter the number of the agent to unregister (or 'q' to quit): "
read -r selection

if [ "$selection" = "q" ] || [ "$selection" = "Q" ]; then
    echo "❌ Cancelled."
    exit 0
fi

# Validate selection is a number
if ! [[ "$selection" =~ ^[0-9]+$ ]]; then
    echo "❌ Error: Invalid selection. Please enter a number."
    exit 1
fi

# Get the selected agent (jq arrays are 0-indexed, so subtract 1)
selected_index=$((selection - 1))
selected_agent=$(echo "$matching_agents" | jq -r ".[$selected_index]")

if [ "$selected_agent" = "null" ] || [ -z "$selected_agent" ]; then
    echo "❌ Error: Invalid selection. Please choose a number from the list."
    exit 1
fi

# Extract agent details
agent_name=$(echo "$selected_agent" | jq -r '.name')
agent_display_name=$(echo "$selected_agent" | jq -r '.displayName')
agent_id=$(echo "$agent_name" | rev | cut -d'/' -f1 | rev)

echo ""
echo "⚠️  You are about to unregister the following agent:"
echo "   Display Name: $agent_display_name"
echo "   Agent ID: $agent_id"
echo "   Full Name: $agent_name"
echo ""
echo "Are you sure you want to proceed? (yes/no): "
read -r confirmation

if [ "$confirmation" != "yes" ]; then
    echo "❌ Cancelled."
    exit 0
fi

# Delete the agent
echo ""
echo "🗑️  Deleting agent..."
DELETE_ENDPOINT="${DISCOVERY_ENGINE_API_BASE_URL}/v1alpha/${agent_name}"

delete_response=$(curl -s -w "\n%{http_code}" -X DELETE \
  -H "Authorization: Bearer ${AUTH_TOKEN}" \
  -H "Content-Type: application/json" \
  -H "X-Goog-User-Project: ${GOOGLE_CLOUD_PROJECT}" \
  "${DELETE_ENDPOINT}")

# Extract response body and status code
http_code=$(echo "$delete_response" | tail -n1)
response_body=$(echo "$delete_response" | sed '$d')

if [ "$http_code" -eq 200 ] || [ "$http_code" -eq 204 ]; then
    echo "✅ Agent successfully unregistered!"
    echo "   Display Name: $agent_display_name"
    echo "   Agent ID: $agent_id"
else
    echo "❌ Failed to unregister agent (HTTP $http_code)"
    echo "📋 Response:"
    echo "$response_body" | jq . 2>/dev/null || echo "$response_body"
    exit 1
fi
