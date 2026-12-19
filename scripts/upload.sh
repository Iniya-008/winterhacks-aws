#!/usr/bin/env bash
# Upload a document to the pipeline and follow the ingest logs.
#   ./scripts/upload.sh schedule data/grap_schedule.pdf
#   ./scripts/upload.sh order    data/orders/2025-11-11_stage3_invoke.pdf
set -euo pipefail
cd "$(dirname "$0")/.."
source .stagewise.env

KIND="$1"; FILE="$2"
case "$KIND" in
  schedule) PREFIX="schedule/" ;;
  order)    PREFIX="orders/" ;;
  *) echo "first argument must be 'schedule' or 'order'"; exit 1 ;;
esac

aws s3 cp "$FILE" "s3://$STAGEWISE_BUCKET/$PREFIX$(basename "$FILE")" --region "$AWS_REGION"
echo "Uploaded. Following logs (Ctrl+C to stop)..."
aws logs tail "/aws/lambda/$STAGEWISE_INGEST_FN" --since 1m --follow --region "$AWS_REGION"
