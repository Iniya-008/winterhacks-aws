#!/usr/bin/env bash
# Deploy the backend with AWS SAM CLI and point the frontend at the new API.
#   BEDROCK_MODEL_ID=apac.amazon.nova-pro-v1:0 ./scripts/deploy.sh
set -euo pipefail
cd "$(dirname "$0")/.."

STACK="${STACK:-stagewise}"            # lowercase: it becomes part of the S3 bucket name
REGION="${AWS_REGION:-ap-south-1}"
MODEL="${BEDROCK_MODEL_ID:-apac.amazon.nova-pro-v1:0}"

echo "==> sam build"
sam build --template template.yaml

echo "==> sam deploy ($STACK in $REGION, model $MODEL)"
sam deploy \
  --stack-name "$STACK" --region "$REGION" --resolve-s3 \
  --capabilities CAPABILITY_IAM \
  --no-confirm-changeset --no-fail-on-empty-changeset \
  --parameter-overrides "BedrockModelId=$MODEL"

out() { aws cloudformation describe-stacks --stack-name "$STACK" --region "$REGION" \
          --query "Stacks[0].Outputs[?OutputKey=='$1'].OutputValue" --output text; }
API_URL="$(out ApiUrl)"
BUCKET="$(out DocsBucketName)"
TABLE="$(out TableName)"
FN="$(out IngestFunctionName)"

printf 'window.STAGEWISE_API = "%s";\n' "$API_URL" > frontend/config.js
cat > .stagewise.env <<EOF
export AWS_REGION=$REGION
export STAGEWISE_API=$API_URL
export STAGEWISE_BUCKET=$BUCKET
export STAGEWISE_TABLE=$TABLE
export STAGEWISE_INGEST_FN=$FN
EOF

echo
echo "API:     $API_URL"
echo "Bucket:  $BUCKET"
echo "Table:   $TABLE"
echo "Saved to .stagewise.env and frontend/config.js"
echo "Next:    ./scripts/upload.sh schedule path/to/grap_schedule.pdf"
