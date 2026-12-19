#!/usr/bin/env python3
"""Run the extraction pipeline on your laptop against real Bedrock, without deploying.
This is the AI person's main loop: tweak prompts, re-run, re-score.

    python scripts/ingest_local.py schedule data/grap_schedule.pdf
    python scripts/ingest_local.py order data/orders/2025-11-11_stage3.pdf
    python scripts/ingest_local.py order data/orders/*.pdf

Writes out/<doc_id>.extracted.json and out/<doc_id>.text.json
"""

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from stagewise import pipeline  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("kind", choices=["schedule", "order"])
    ap.add_argument("files", nargs="+")
    ap.add_argument("--out", default=str(ROOT / "out"))
    ap.add_argument("--textract", action="store_true", help="use Textract for scanned pages")
    a = ap.parse_args()

    import boto3
    os.environ.setdefault("BEDROCK_REGION", os.environ.get("AWS_REGION", "ap-south-1"))
    extractor = pipeline.make_extractor()
    textract = boto3.client("textract", region_name=os.environ["BEDROCK_REGION"]) if a.textract else None
    out = Path(a.out)
    out.mkdir(exist_ok=True)

    for f in a.files:
        extractor.calls = []
        key = ("schedule/" if a.kind == "schedule" else "orders/") + Path(f).name
        extracted, document = pipeline.run(key, Path(f).read_bytes(), extractor, textract=textract, kind=a.kind)
        doc_id = extracted["doc_id"]
        (out / f"{doc_id}.extracted.json").write_text(json.dumps(extracted, ensure_ascii=False, indent=2))
        (out / f"{doc_id}.text.json").write_text(json.dumps(document, ensure_ascii=False))
        if a.kind == "schedule":
            r = extracted["report"]
            print(f"{doc_id}: {r['rules_after_dedupe']} rules, verification {r['verification']}, citation-valid {r['citation_valid_rate']}")
            for rule in extracted["rules"]:
                if rule["verification"]["status"] != "verified":
                    print(f"   {rule['rule_id']:>8} {rule['verification']['status']}: {'; '.join(rule['verification']['notes'])}")
        else:
            o = extracted["order"]
            acts = ", ".join(f"{x['type']} S{x['stage']} [{x['verification']['status']}]" for x in o["actions"])
            print(f"{doc_id}: issued {o.get('issued_on')} {o.get('issued_time') or ''} -> {acts}")
        tokens = sum(c["usage"].get("inputTokens", 0) + c["usage"].get("outputTokens", 0) for c in extracted["bedrock_calls"])
        print(f"   bedrock calls: {len(extracted['bedrock_calls'])}, tokens: {tokens}")


if __name__ == "__main__":
    main()
