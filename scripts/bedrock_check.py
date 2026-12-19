#!/usr/bin/env python3
"""Run this in the FIRST HOUR. It answers: can this AWS account call Bedrock,
which model should we use, and does tool calling work?

    python scripts/bedrock_check.py --region ap-south-1
    python scripts/bedrock_check.py --region ap-south-1 --model apac.amazon.nova-pro-v1:0
"""

import argparse
import sys
import time

import boto3

PREFERRED = ["nova-pro", "claude-sonnet", "claude-haiku", "nova-lite"]


def candidates(region: str) -> list[str]:
    bedrock = boto3.client("bedrock", region_name=region)
    ids = []
    try:
        for p in bedrock.list_inference_profiles(maxResults=100).get("inferenceProfileSummaries", []):
            ids.append(p["inferenceProfileId"])
    except Exception as e:
        print(f"  (could not list inference profiles: {e})")
    try:
        for m in bedrock.list_foundation_models(byOutputModality="TEXT").get("modelSummaries", []):
            if "ON_DEMAND" in m.get("inferenceTypesSupported", []):
                ids.append(m["modelId"])
    except Exception as e:
        print(f"  (could not list foundation models: {e})")
    ranked = [i for p in PREFERRED for i in ids if p in i]
    return list(dict.fromkeys(ranked))


def try_model(region: str, model_id: str) -> bool:
    rt = boto3.client("bedrock-runtime", region_name=region)
    tool = {"toolSpec": {"name": "record", "description": "record a number",
                         "inputSchema": {"json": {"type": "object", "required": ["n"], "properties": {"n": {"type": "integer"}}}}}}
    t0 = time.time()
    try:
        resp = rt.converse(modelId=model_id, messages=[{"role": "user", "content": [{"text": "Record the number 42."}]}],
                           toolConfig={"tools": [tool], "toolChoice": {"tool": {"name": "record"}}},
                           inferenceConfig={"maxTokens": 200, "temperature": 0})
    except Exception as e:
        print(f"  FAIL {model_id}: {str(e)[:200]}")
        return False
    blocks = resp["output"]["message"]["content"]
    ok = any(b.get("toolUse", {}).get("input", {}).get("n") == 42 for b in blocks)
    print(f"  {'OK  ' if ok else 'ODD '} {model_id}  {int((time.time() - t0) * 1000)} ms  usage={resp.get('usage')}")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--region", default="ap-south-1")
    ap.add_argument("--model")
    a = ap.parse_args()
    ident = boto3.client("sts").get_caller_identity()
    print(f"Account {ident['Account']}  region {a.region}")
    models = [a.model] if a.model else candidates(a.region)[:6]
    if not models:
        print("No candidate models found. Open the Bedrock console > Model access in this region.")
        sys.exit(1)
    working = [m for m in models if try_model(a.region, m)]
    if working:
        print(f"\nUse this:\n  export BEDROCK_MODEL_ID={working[0]}\n  (and pass it to scripts/deploy.sh)")
    else:
        print("\nNo model worked. Check Model access in the Bedrock console, the region, and your credits/limits.")
        sys.exit(1)


if __name__ == "__main__":
    main()
