#!/usr/bin/env bash
# Deploy frontend/ to AWS Amplify Hosting (manual deploy, no Git connection needed).
# Run scripts/deploy.sh first so frontend/config.js points at the API.
set -euo pipefail
cd "$(dirname "$0")/.."
REGION="${AWS_REGION:-ap-south-1}"
APP_NAME="${APP_NAME:-stagewise}"
BRANCH="main"

APP_ID="$(aws amplify list-apps --region "$REGION" --query "apps[?name=='$APP_NAME'].appId | [0]" --output text)"
if [ "$APP_ID" = "None" ] || [ -z "$APP_ID" ]; then
  APP_ID="$(aws amplify create-app --name "$APP_NAME" --region "$REGION" --query app.appId --output text)"
  echo "Created Amplify app $APP_ID"
fi
aws amplify get-branch --app-id "$APP_ID" --branch-name "$BRANCH" --region "$REGION" >/dev/null 2>&1 \
  || aws amplify create-branch --app-id "$APP_ID" --branch-name "$BRANCH" --region "$REGION" >/dev/null

mkdir -p build
rm -f build/frontend.zip
(cd frontend && zip -qr ../build/frontend.zip . -x '.*')

read -r JOB_ID UPLOAD_URL < <(aws amplify create-deployment --app-id "$APP_ID" --branch-name "$BRANCH" \
  --region "$REGION" --query "[jobId, zipUploadUrl]" --output text)
curl -sS --fail -T build/frontend.zip "$UPLOAD_URL" >/dev/null
aws amplify start-deployment --app-id "$APP_ID" --branch-name "$BRANCH" --job-id "$JOB_ID" --region "$REGION" >/dev/null

echo "Deploying... live in ~30s at:"
echo "  https://$BRANCH.$APP_ID.amplifyapp.com"
