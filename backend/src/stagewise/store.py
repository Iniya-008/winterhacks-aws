"""DynamoDB single-table storage.

pk                 sk                         body
RULESET            ACTIVE                     the schedule ruleset in use
RULESET            <doc_id>                   every ruleset ever extracted
ORDER              <issued_on>#<order_id>     one extracted order
EVAL               LATEST                     accuracy results
"""

from __future__ import annotations

import json
import os
from decimal import Decimal


def _dumps(obj) -> str:
    return json.dumps(obj, ensure_ascii=False, default=lambda o: float(o) if isinstance(o, Decimal) else str(o))


class Store:
    def __init__(self, table=None):
        if table is None:
            import boto3
            table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
        self.table = table

    def _put(self, pk: str, sk: str, body: dict, **extra):
        self.table.put_item(Item={"pk": pk, "sk": sk, "body": _dumps(body), **extra})

    def _get(self, pk: str, sk: str):
        item = self.table.get_item(Key={"pk": pk, "sk": sk}).get("Item")
        return json.loads(item["body"]) if item else None

    # rulesets
    def put_ruleset(self, ruleset: dict, activate: bool = True):
        self._put("RULESET", ruleset["doc_id"], ruleset)
        if activate:
            self._put("RULESET", "ACTIVE", ruleset)

    def active_ruleset(self) -> dict | None:
        return self._get("RULESET", "ACTIVE")

    # orders
    def put_order(self, extracted: dict):
        order = extracted["order"]
        self._put("ORDER", f"{order.get('issued_on', '0000-00-00')}#{order['order_id']}", extracted)

    def orders(self) -> list[dict]:
        from boto3.dynamodb.conditions import Key
        items, kwargs = [], {"KeyConditionExpression": Key("pk").eq("ORDER")}
        while True:
            resp = self.table.query(**kwargs)
            items += resp.get("Items", [])
            if "LastEvaluatedKey" not in resp:
                break
            kwargs["ExclusiveStartKey"] = resp["LastEvaluatedKey"]
        return [json.loads(i["body"]) for i in items]

    # eval
    def put_eval(self, results: dict):
        self._put("EVAL", "LATEST", results)

    def eval_results(self) -> dict | None:
        return self._get("EVAL", "LATEST")


class MemoryStore(Store):
    """Same interface, in memory. Used by tests and the local server."""

    def __init__(self):
        self.data: dict[tuple, dict] = {}

    def _put(self, pk, sk, body, **extra):
        self.data[(pk, sk)] = json.loads(_dumps(body))

    def _get(self, pk, sk):
        return self.data.get((pk, sk))

    def orders(self):
        return [v for (pk, _), v in sorted(self.data.items()) if pk == "ORDER"]
