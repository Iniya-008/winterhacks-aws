#!/usr/bin/env python3
"""Score extractions in out/ against gold labels in eval/gold/.

    python eval/run_eval.py                      # prints a table, writes eval/results.json
    python eval/run_eval.py --push-table NAME    # also stores results in DynamoDB for the web app
"""

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend" / "src"))

from stagewise.eval_score import score_all  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--pred", default=str(ROOT / "out"))
    ap.add_argument("--gold", default=str(ROOT / "eval" / "gold"))
    ap.add_argument("--out", default=str(ROOT / "eval" / "results.json"))
    ap.add_argument("--push-table")
    a = ap.parse_args()

    res = score_all(Path(a.pred), Path(a.gold))
    Path(a.out).write_text(json.dumps(res, indent=2))
    h = res["headline"]
    print(f"\nRULES   {h['rules_exactly_right']}/{h['rules_total']} exactly right ({h['rules_pct']}%)   overclaims: {h['overclaims']}")
    for s in res["schedules"]:
        print(f"  {s['doc_id']}: precision {s['precision']} recall {s['recall']} citation-valid {s['citation_valid_rate']}")
        for m in s["field_mismatches"]:
            print(f"     {m['rule']}: {'; '.join(m['wrong'])}")
        if s["missed_rules"]:
            print(f"     missed: {', '.join(s['missed_rules'])}")
        if s["extra_rules"]:
            print(f"     extra:  {', '.join(s['extra_rules'])}")
    print(f"ORDERS  {h['orders_exactly_right']}/{h['orders_total']} exactly right")
    for o in res["orders"]:
        flag = "ok " if o["exactly_right"] else "XX "
        print(f"  {flag}{o['doc_id']}  missed={o['missed_actions']} extra={o['extra_actions']} date_ok={o['issued_on_right']}")
    if res["not_yet_extracted"]:
        print(f"\nGold files with no extraction yet: {', '.join(res['not_yet_extracted'])}")
    print(f"\nWrote {a.out}")

    if a.push_table:
        import boto3
        boto3.resource("dynamodb").Table(a.push_table).put_item(Item={"pk": "EVAL", "sk": "LATEST", "body": json.dumps(res)})
        print(f"Pushed to DynamoDB table {a.push_table}")


if __name__ == "__main__":
    main()
