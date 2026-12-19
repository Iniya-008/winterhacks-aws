"""S3 upload -> text (pypdf, Textract fallback) -> Bedrock -> code verification -> DynamoDB.

Upload to:
  s3://<bucket>/schedule/<name>.pdf   the GRAP schedule (rulebook)
  s3://<bucket>/orders/<name>.pdf     a CAQM order (invoke / revoke / relax)
"""

from __future__ import annotations

import json
import logging
import os
import urllib.parse

import boto3

from stagewise import pipeline
from stagewise.store import Store

log = logging.getLogger()
log.setLevel(logging.INFO)

s3 = boto3.client("s3")
textract = boto3.client("textract") if os.environ.get("USE_TEXTRACT", "true") == "true" else None
store = Store()


def handler(event, context):
    results = []
    for record in event.get("Records", []):
        bucket = record["s3"]["bucket"]["name"]
        key = urllib.parse.unquote_plus(record["s3"]["object"]["key"])
        if not (key.startswith("schedule/") or key.startswith("orders/")):
            continue
        log.info("ingesting s3://%s/%s", bucket, key)
        body = s3.get_object(Bucket=bucket, Key=key)["Body"].read()

        extractor = pipeline.make_extractor()
        extracted, document = pipeline.run(key, body, extractor, textract=textract)

        doc_id = extracted["doc_id"]
        s3.put_object(Bucket=bucket, Key=f"processed/{doc_id}.extracted.json",
                      Body=json.dumps(extracted, ensure_ascii=False, indent=2).encode(), ContentType="application/json")
        s3.put_object(Bucket=bucket, Key=f"processed/{doc_id}.text.json",
                      Body=json.dumps(document, ensure_ascii=False).encode(), ContentType="application/json")

        if extracted["kind"] == "schedule":
            store.put_ruleset(extracted)
            summary = extracted["report"]
        else:
            store.put_order(extracted)
            o = extracted["order"]
            summary = {"actions": [(a["type"], a["stage"], a["verification"]["status"]) for a in o["actions"]]}
        log.info("done %s: %s", doc_id, json.dumps(summary))
        results.append({"key": key, "doc_id": doc_id, "summary": summary})
    return {"ingested": results}
