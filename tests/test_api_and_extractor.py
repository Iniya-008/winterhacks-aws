import json

from conftest import FakeBedrock
from stagewise.extractor import BedrockExtractor, RULES_TOOL
from stagewise.store import MemoryStore
from handlers import api as api_mod


def test_tool_schema_is_plain_json_schema():
    s = RULES_TOOL["toolSpec"]["inputSchema"]["json"]
    item = s["properties"]["rules"]["items"]
    assert "rule_id" not in item["properties"] and "verification" not in item["properties"]
    assert "$schema" not in json.dumps(s)


def test_extractor_forces_tool_and_logs_usage(schedule_doc):
    fake = FakeBedrock([{"rules": []}])
    ext = BedrockExtractor(fake, "m")
    out = ext.extract_schedule(schedule_doc)
    req = fake.requests[0]
    assert req["toolConfig"]["toolChoice"] == {"tool": {"name": "record_rules"}}
    assert req["inferenceConfig"]["temperature"] == 0.0
    assert "[p2 L7]" in req["messages"][0]["content"][0]["text"]
    assert out["bedrock_calls"][0]["usage"]["inputTokens"] == 100


def test_api_routes(ruleset, invoke3):
    st = MemoryStore()
    st.put_ruleset(ruleset)
    st.put_order({"order": invoke3})
    status, fams = api_mod.route("GET", "/families", {}, st)
    assert status == 200 and len(fams) == 3
    status, b = api_mod.route("GET", "/briefing", {"family": "priya", "date": "2026-12-19"}, st)
    assert status == 200 and b["grap"]["stage"] == 3
    assert api_mod.route("GET", "/briefing", {"family": "nobody"}, st)[0] == 404
    assert api_mod.route("GET", "/briefing", {"family": "priya", "date": "bad"}, st)[0] == 400
    status, rules = api_mod.route("GET", "/rules", {}, st)
    assert len(rules["rules"]) == 11
    status, state = api_mod.route("GET", "/state", {}, st)
    assert status == 200 and "Gurugram" in state["stages_now"]


def test_eval_scoring(ruleset, invoke3, tmp_path):
    import shutil
    from conftest import FIX
    from stagewise.eval_score import score_all
    (tmp_path / "synthetic-schedule.extracted.json").write_text(json.dumps(ruleset))
    (tmp_path / "test-order-invoke-3.extracted.json").write_text(json.dumps({"doc_id": "test-order-invoke-3", "order": invoke3}))
    res = score_all(tmp_path, FIX / "gold")
    s = res["schedules"][0]
    # gold has 11 rules incl. a made-up S4-C10 the model missed; S3-C99 is unverified so not counted as extra
    assert (s["found"], s["exactly_right"], s["gold_rules"]) == (10, 10, 11)
    assert s["missed_rules"] == ["S4-C10"] and s["extra_rules"] == []
    assert s["overclaims"] == 0  # S3-C12 was downgraded by code before scoring
    assert res["headline"]["orders_exactly_right"] == 1
