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
# ADK AGENT TEMPLATE DEPLOYMENT SCRIPT
# =============================================================================

set -euo pipefail  # Exit on error, undefined variables, and pipe failures

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

printf "${YELLOW}🚀 ADK Agent Template Deployment Script${NC}\n"
echo "==================================="

# Check if .env file exists
if [ ! -f ".env" ]; then
    printf "${RED}❌ Error: .env file not found${NC}\n"
    echo "Creating from example..."
    cp .env.example .env
    printf "${YELLOW}Please edit .env with your configuration and run again${NC}\n"
    exit 1
fi

# Load environment variables
echo "Loading configuration from .env..."
source .env

# Validate required variables
if [ -z "${GOOGLE_CLOUD_PROJECT:-}" ]; then
    printf "${RED}❌ Error: GOOGLE_CLOUD_PROJECT not set in .env${NC}\n"
    exit 1
fi

PROJECT_ID="${GOOGLE_CLOUD_PROJECT}"
BUCKET_NAME="${STAGING_BUCKET:-${PROJECT_ID}-agent-staging}"

echo "📋 Configuration:"
echo "   Project: ${PROJECT_ID}"
echo "   Location: ${GOOGLE_CLOUD_LOCATION:-us-central1}"
echo "   Bucket: gs://${BUCKET_NAME}"
echo ""

# Enable required APIs
echo "🔧 Enabling required APIs..."
APIS="aiplatform.googleapis.com discoveryengine.googleapis.com storage-api.googleapis.com"
for api in $APIS; do
    gcloud services enable $api --project=$PROJECT_ID --quiet &
done
wait
printf "${GREEN}✅ APIs enabled${NC}\n"

# Create staging bucket if needed
if ! gsutil ls -b gs://${BUCKET_NAME} &> /dev/null; then
    echo "Creating staging bucket..."
    gsutil mb -p ${PROJECT_ID} gs://${BUCKET_NAME}
fi

# --- DEPLOYMENT WORKFLOW ---

printf "\n${YELLOW}STEP 1: Deploying to Agent Engine...${NC}\n"
TEMP_OUTPUT=$(mktemp)
uv run python deploy_to_agent_engine.py 2>&1 | tee "$TEMP_OUTPUT"
if [ ${PIPESTATUS[0]} -ne 0 ]; then
    printf "${RED}❌ Deployment failed${NC}\n"
    rm -f "$TEMP_OUTPUT"
    exit 1
fi
REASONING_ENGINE_URI=$(tail -n 1 "$TEMP_OUTPUT")
rm -f "$TEMP_OUTPUT"
printf "${GREEN}✅ Deployed: $REASONING_ENGINE_URI${NC}\n"

# Save URI to .env
grep -v "^REASONING_ENGINE=" .env > .env.tmp 2>/dev/null || true
echo "REASONING_ENGINE=$REASONING_ENGINE_URI" >> .env.tmp
mv .env.tmp .env

printf "\n${YELLOW}STEP 2: Creating/Verifying Authorization...${NC}\n"
if ! ./scripts/create_authorization.sh; then
    # Check if the error is "already exists" (409)
    if grep -q "ALREADY_EXISTS" <<<"$(./scripts/create_authorization.sh 2>&1)"; then
        printf "${YELLOW}⚠️  Authorization already exists, continuing...${NC}\n"
    else
        printf "${RED}❌ Authorization creation failed${NC}\n"
        exit 1
    fi
fi
printf "${GREEN}✅ Authorization step complete${NC}\n"

printf "\n${YELLOW}STEP 3: Linking Agent to Authorization...${NC}\n"
export REASONING_ENGINE=$REASONING_ENGINE_URI
./scripts/create_or_patch_agent.sh
if [ $? -ne 0 ]; then
    printf "${RED}❌ Agent linking failed${NC}\n"
    exit 1
fi
printf "${GREEN}✅ Agent linked${NC}\n"

printf "\n${GREEN}🎉 Deployment complete!${NC}\n\n"
echo "Next steps:"
echo "• Test in Agentspace or Vertex AI console"
echo "• Monitor logs in Cloud Console"
echo "• Run ./scripts/cleanup.sh to remove all resources"
