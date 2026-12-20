"""Trust Loop, change detection, contradictory orders and AI failure."""
from datetime import date, datetime

import pytest

from stagewise import engine
from stagewise.doctext import load_text
from stagewise.extractor import BedrockExtractor
from stagewise.store import MemoryStore
from stagewise.verify import verify_rule
from handlers import api as api_mod


def _order(order_id, issued_on, issued_time, actions):
    return {"order_id": order_id, "issued_on": issued_on, "issued_time": issued_time, "effective": "immediate", "actions": actions}


def _action(kind, stage, status="verified", notes=None):
    return {"type": kind, "stage": stage, "areas": ["NCR"], "description": "", "clauses": [],
            "verification": {"status": status, "notes": notes or []},
            "source": {"page": 1, "line_start": 1, "line_end": 1, "quote": f"{kind} Stage-{stage}"}}


# ---------------- Trust Loop ----------------
def test_trust_loop_reports_simulated_mode_and_rejections(ruleset, invoke3, families):
    b = engine.briefing(families["priya"], ruleset, [invoke3], date(2026, 12, 19))
    t = b["trust"]
    assert t["mode"] == "simulated" and b["mode"] == "simulated"
    assert [s["key"] for s in t["steps"]] == ["source", "extract", "verify", "interpret", "personalise", "confirm"]
    verify = next(s for s in t["steps"] if s["key"] == "verify")
    assert verify["status"] == "warn" and "1 rejected" in verify["summary"] and "downgraded" in verify["summary"]
    assert t["rejected"][0]["rule_id"] == "S3-C99"
    assert any("Simulated data" in w for w in t["warnings"])


def test_real_model_is_not_labelled_simulated(ruleset):
    assert engine.extraction_mode({**ruleset, "model_id": "apac.amazon.nova-pro-v1:0"}) == "bedrock"
    assert engine.extraction_mode({**ruleset, "model_id": ""}) == "simulated"


# ---------------- change detection ----------------
def test_changes_after_stage3_order(ruleset, invoke3, families):
    c = engine.changes(families["priya"], ruleset, [invoke3], date(2026, 12, 18), date(2026, 12, 19))
    assert (c["before"]["stage"], c["after"]["stage"]) == (0, 3)
    got = {(x["who"], x["kind"], x["after"]["tag"]) for x in c["changed"]}
    assert got == {("Aarav", "new", "Hybrid"), ("Diesel SUV", "new", "Don't drive"), ("Priya", "new", "Maybe WFH")}
    assert [u["who"] for u in c["unchanged"]] == ["Diya"]
    for x in c["changed"]:
        assert x["caused_by"][0]["doc_id"] == "test-order-invoke-3"   # every change names its order
        assert x["rule_citations"]                                     # and the schedule line


def test_changes_after_relaxation(ruleset, invoke3, relax, families):
    c = engine.changes(families["priya"], ruleset, [invoke3, relax], date(2026, 12, 19), date(2026, 12, 20))
    aarav = next(x for x in c["changed"] if x["who"] == "Aarav")
    assert aarav["after"]["verdict"] == "RELAXED" and aarav["kind"] == "modified"
    assert aarav["caused_by"][0]["doc_id"] == "test-order-relax"


def test_no_order_in_between_means_no_changes(ruleset, invoke3, families):
    c = engine.changes(families["priya"], ruleset, [invoke3], date(2026, 12, 19), date(2026, 12, 22))
    assert c["changed"] == [] and c["orders_between"] == []


def test_revoke_explains_eased_rules(ruleset, invoke3, families):
    revoke = _order("rev", "2026-12-21", "10:00", [_action("revoke", 3)])
    c = engine.changes(families["priya"], ruleset, [invoke3, revoke], date(2026, 12, 21), date(2026, 12, 22))
    assert {x["kind"] for x in c["changed"]} == {"eased"}
    assert all(x["caused_by"][0]["doc_id"] == "rev" for x in c["changed"])


# ---------------- contradictory and unverified orders ----------------
def test_contradictory_orders_at_same_time_keep_stricter_stage_and_warn(ruleset, families):
    a = _order("order-a", "2026-12-18", "21:00", [_action("invoke", 4)])
    b = _order("order-b", "2026-12-18", "21:00", [_action("revoke", 3)])
    st = engine.grap_state([a, b], "GURUGRAM", datetime(2026, 12, 19, 7, tzinfo=engine.IST))
    assert st.stage == 4 and st.conflicts and st.conflicts[0]["orders"] == ["order-a", "order-b"]
    br = engine.briefing(families["priya"], ruleset, [a, b], date(2026, 12, 19))
    assert any("disagree" in w for w in br["trust"]["warnings"])


def test_unverified_order_action_is_ignored_and_reported(ruleset, families):
    bad = _order("fake-order", "2026-12-18", "21:00", [_action("invoke", 4, "unverified", ["quote not found"])])
    br = engine.briefing(families["priya"], ruleset, [bad], date(2026, 12, 19))
    assert br["grap"]["stage"] == 0
    assert any("fake-order" in w and "ignored" in w for w in br["trust"]["warnings"])


def test_lower_stage_order_does_not_replace_the_citation(ruleset, invoke3):
    s2 = _order("stage2-later", "2026-12-18", "22:00", [_action("invoke", 2)])
    st = engine.grap_state([invoke3, s2], "GURUGRAM", datetime(2026, 12, 19, 7, tzinfo=engine.IST))
    assert st.stage == 3 and st.invoked_by["order_id"] == "test-order-invoke-3"


# ---------------- unsupported / incomplete AI claims ----------------
def test_incomplete_claim_is_unusable(schedule_doc):
    rule = {"stage": 3, "clause": "11", "category": "school", "obligation": "mandatory", "areas": ["NCR"],
            "school": None, "plain_summary": "Schools change.",
            "source": {"page": 2, "line_start": 7, "line_end": 8, "quote": "shall conduct classes in schools for"}}
    assert verify_rule(schedule_doc, rule)["verification"]["status"] == "unverified"


# ---------------- AI service failure ----------------
class _Down:
    def converse(self, **kw):
        raise RuntimeError("Bedrock unavailable")


def test_bedrock_failure_raises_instead_of_inventing_rules(schedule_doc):
    with pytest.raises(RuntimeError):
        BedrockExtractor(_Down(), "m").extract_schedule(schedule_doc)


def test_schema_invalid_order_is_never_used(families, ruleset):
    from stagewise.fake import FakeBedrock
    doc = load_text("bad-order", "No. X\nthe Sub-Committee hereby invokes Stage-IV")
    bad = {"issued_on": "18-12-2026", "effective": "immediate", "actions": [{"type": "invoke", "stage": 4, "areas": ["NCR"],
           "description": "", "source": {"page": 1, "line_start": 2, "line_end": 2, "quote": "hereby invokes Stage-IV"}}]}
    order = BedrockExtractor(FakeBedrock([bad, bad]), "m").extract_order(doc)["order"]
    assert order["verification"]["schema_errors"]
    assert engine.grap_state([order], "GURUGRAM", datetime(2026, 12, 25, tzinfo=engine.IST)).stage == 0


# ---------------- API ----------------
def test_changes_api(ruleset, invoke3):
    st = MemoryStore()
    st.put_ruleset(ruleset)
    st.put_order({"order": invoke3})
    status, body = api_mod.route("GET", "/changes", {"family": "priya", "from": "2026-12-18", "to": "2026-12-19"}, st)
    assert status == 200 and len(body["changed"]) == 3
    assert api_mod.route("GET", "/changes", {"family": "priya", "from": "2026-12-19", "to": "2026-12-19"}, st)[0] == 400
    assert api_mod.route("GET", "/changes", {"family": "priya", "to": "soon"}, st)[0] == 400
    assert api_mod.route("GET", "/changes", {"family": "nobody"}, st)[0] == 404


def test_missing_schedule_is_an_explicit_error():
    status, body = api_mod.route("GET", "/briefing", {"family": "priya"}, MemoryStore())
    assert status == 503 and "schedule" in body["error"]


def test_judge_walkthrough_runs(capsys):
    import importlib.util
    from pathlib import Path
    path = Path(__file__).resolve().parents[1] / "scripts" / "judge.py"
    spec = importlib.util.spec_from_file_location("judge", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    mod.main()
    out = capsys.readouterr().out
    assert "NOT a real CAQM order" in out and "S3-C99" in out and "Hybrid -> Relaxed" in out
