"""HTTP API (API Gateway HTTP API, payload v2).

GET /families                     the three sample profiles
GET /briefing?family=priya[&date=YYYY-MM-DD]
GET /state                        stage in force per area, ruleset stats, accuracy
GET /rules                        the verified rulebook (for the "Rulebook" tab)
GET /changes?family=priya[&to=YYYY-MM-DD][&from=YYYY-MM-DD]   what changed, with the orders that caused it
"""

from __future__ import annotations

import json
from datetime import date, timedelta

from stagewise import engine, resource_json
from stagewise.areas import AREA_LABELS, NCR_AREAS
from stagewise.store import Store

FAMILIES = {f["id"]: f for f in resource_json("families.json")}
_store = None


def store() -> Store:
    global _store
    if _store is None:
        _store = Store()
    return _store


def _resp(status: int, body) -> dict:
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json", "cache-control": "no-store"},
        "body": json.dumps(body, ensure_ascii=False),
    }


def _orders(st: Store) -> list[dict]:
    return [o["order"] for o in st.orders()]


def route(method: str, path: str, query: dict, st: Store) -> tuple[int, object]:
    path = "/" + path.strip("/").split("/")[-1] if path.strip("/") else "/"
    if method != "GET":
        return 405, {"error": "method not allowed"}

    if path == "/families":
        return 200, list(FAMILIES.values())

    ruleset = st.active_ruleset()
    if path == "/briefing":
        fam = FAMILIES.get(query.get("family", ""))
        if not fam:
            return 404, {"error": "unknown family", "families": list(FAMILIES)}
        if not ruleset:
            return 503, {"error": "no GRAP schedule ingested yet. Upload it to s3://<bucket>/schedule/"}
        try:
            target = date.fromisoformat(query["date"]) if query.get("date") else None
        except ValueError:
            return 400, {"error": "date must be YYYY-MM-DD"}
        return 200, engine.briefing(fam, ruleset, _orders(st), target)

    if path == "/changes":
        fam = FAMILIES.get(query.get("family", ""))
        if not fam:
            return 404, {"error": "unknown family", "families": list(FAMILIES)}
        if not ruleset:
            return 503, {"error": "no GRAP schedule ingested yet. Upload it to s3://<bucket>/schedule/"}
        try:
            to = date.fromisoformat(query["to"]) if query.get("to") else engine.default_target()
            frm = date.fromisoformat(query["from"]) if query.get("from") else to - timedelta(days=1)
        except ValueError:
            return 400, {"error": "dates must be YYYY-MM-DD"}
        if frm >= to:
            return 400, {"error": "'from' must be before 'to'"}
        return 200, engine.changes(fam, ruleset, _orders(st), frm, to)

    if path == "/rules":
        if not ruleset:
            return 200, {"rules": [], "report": None}
        return 200, {"doc_id": ruleset["doc_id"], "model_id": ruleset.get("model_id"),
                     "report": ruleset.get("report"), "rules": ruleset["rules"]}

    if path == "/state":
        orders = _orders(st)
        as_of = engine.datetime.now(engine.IST)
        stages = {AREA_LABELS[a]: engine.grap_state(orders, a, as_of).stage for a in NCR_AREAS if a != "OTHER_NCR"}
        return 200, {"stages_now": stages, "orders_ingested": len(orders),
                     "ruleset": ruleset and {"doc_id": ruleset["doc_id"], "report": ruleset.get("report")},
                     "accuracy": st.eval_results()}

    return 404, {"error": "not found"}


def handler(event, context):
    method = event.get("requestContext", {}).get("http", {}).get("method", "GET")
    path = event.get("rawPath", "/")
    query = event.get("queryStringParameters") or {}
    try:
        status, body = route(method, path, query, store())
    except Exception as e:  # never leak a stack trace to the page
        print("ERROR", repr(e))
        status, body = 500, {"error": "internal error"}
    return _resp(status, body)
