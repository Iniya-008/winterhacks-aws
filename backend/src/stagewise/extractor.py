"""Amazon Bedrock extraction. The model reads; it never decides.

Uses the Bedrock Converse API with a forced tool call so the output is JSON
that matches our schema. Every result then goes through verify.py.
"""

from __future__ import annotations

import copy
import json
import logging
import random
import time

from . import resource_json, resource_text
from .doctext import Document, chunk_pages
from .verify import schema_errors, verify_order, verify_rule

log = logging.getLogger(__name__)


def _strip_for_tool(schema: dict) -> dict:
    """Bedrock tool schemas: drop $schema/$id and code-only fields."""
    s = copy.deepcopy(schema)
    for key in ("$schema", "$id", "title"):
        s.pop(key, None)
    return s


def _rule_item_schema() -> dict:
    s = _strip_for_tool(resource_json("schemas", "rule.schema.json"))
    s["properties"].pop("rule_id", None)
    s["properties"].pop("verification", None)
    return s


def _order_schema() -> dict:
    s = _strip_for_tool(resource_json("schemas", "order.schema.json"))
    s["properties"].pop("order_id", None)
    s["properties"]["actions"]["items"]["properties"].pop("verification", None)
    return s


RULES_TOOL = {
    "toolSpec": {
        "name": "record_rules",
        "description": "Record every GRAP schedule action found in this chunk.",
        "inputSchema": {"json": {
            "type": "object",
            "required": ["rules"],
            "properties": {"rules": {"type": "array", "items": _rule_item_schema()}},
        }},
    }
}

ORDER_TOOL = {
    "toolSpec": {
        "name": "record_order",
        "description": "Record what this CAQM order does.",
        "inputSchema": {"json": _order_schema()},
    }
}


class BedrockExtractor:
    def __init__(self, bedrock_runtime, model_id: str, max_tokens: int = 8000, temperature: float = 0.0):
        self.client = bedrock_runtime
        self.model_id = model_id
        self.max_tokens = max_tokens
        self.temperature = temperature
        self.calls: list[dict] = []  # usage log for the writeup

    # ---------- low level ----------
    def _converse(self, system: str, user_text: str, tool: dict) -> dict:
        tool_name = tool["toolSpec"]["name"]
        messages = [{"role": "user", "content": [{"text": user_text}]}]
        tool_config = {"tools": [tool], "toolChoice": {"tool": {"name": tool_name}}}
        for attempt in range(5):
            try:
                t0 = time.time()
                try:
                    resp = self.client.converse(
                        modelId=self.model_id,
                        system=[{"text": system}],
                        messages=messages,
                        toolConfig=tool_config,
                        inferenceConfig={"maxTokens": self.max_tokens, "temperature": self.temperature},
                    )
                except Exception as e:  # some models only accept toolChoice "any"
                    if "toolChoice" in str(e) and tool_config["toolChoice"] != {"any": {}}:
                        tool_config["toolChoice"] = {"any": {}}
                        continue
                    raise
                self.calls.append({"tool": tool_name, "ms": int((time.time() - t0) * 1000), "usage": resp.get("usage", {})})
                return self._tool_input(resp, tool_name)
            except Exception as e:
                code = getattr(e, "response", {}).get("Error", {}).get("Code", "")
                if code in ("ThrottlingException", "ServiceUnavailableException", "ModelTimeoutException") and attempt < 4:
                    time.sleep((2 ** attempt) + random.random())
                    continue
                raise
        raise RuntimeError("Bedrock call failed after retries")

    @staticmethod
    def _tool_input(resp: dict, tool_name: str) -> dict:
        content = resp["output"]["message"]["content"]
        for block in content:
            if "toolUse" in block and block["toolUse"].get("name") == tool_name:
                return block["toolUse"]["input"]
        # Fallback: model answered in text with JSON
        for block in content:
            if "text" in block:
                text = block["text"]
                start, end = text.find("{"), text.rfind("}")
                if start != -1 and end > start:
                    return json.loads(text[start:end + 1])
        raise ValueError("model returned no tool call")

    # ---------- schedule ----------
    def extract_schedule(self, doc: Document) -> dict:
        system = resource_text("prompts", "extract_schedule.md")
        raw_rules: list[dict] = []
        for idx, pages in enumerate(chunk_pages(doc)):
            text = "\n".join(p.numbered() for p in pages)
            user = (f"Document '{doc.doc_id}', chunk {idx + 1} (pages {pages[0].number}-{pages[-1].number}).\n"
                    f"Extract every GRAP action in this text.\n\n<document>\n{text}\n</document>")
            out = self._converse(system, user, RULES_TOOL)
            raw_rules.extend(out.get("rules", []))

        verified = [verify_rule(doc, r) for r in raw_rules]
        rules = _dedupe(verified)
        return {
            "doc_id": doc.doc_id,
            "kind": "schedule",
            "model_id": self.model_id,
            "rules": rules,
            "report": _report(rules, raw_count=len(raw_rules)),
            "bedrock_calls": self.calls,
        }

    # ---------- order ----------
    def extract_order(self, doc: Document) -> dict:
        system = resource_text("prompts", "extract_order.md")
        user = f"Order '{doc.doc_id}'.\n\n<document>\n{doc.numbered()}\n</document>"
        out = self._converse(system, user, ORDER_TOOL)
        errors = schema_errors(out, "order")
        if errors:  # one repair attempt, telling the model exactly what was wrong
            log.warning("order schema errors, retrying: %s", errors)
            user += "\n\nYour previous answer had these schema errors; fix them:\n" + "\n".join(errors[:20])
            out = self._converse(system, user, ORDER_TOOL)
        order = verify_order(doc, out)
        order["order_id"] = doc.doc_id
        return {"doc_id": doc.doc_id, "kind": "order", "model_id": self.model_id, "order": order, "bedrock_calls": self.calls}


_STATUS_RANK = {"verified": 0, "verified_relocated": 1, "unverified": 2}


def _dedupe(rules: list[dict]) -> list[dict]:
    """Chunks overlap by one page, so the same clause can come back twice. Keep the best-verified copy."""
    best: dict[tuple, dict] = {}
    for r in rules:
        key = (r.get("stage"), r.get("rule_id"), r.get("category"))
        cur = best.get(key)
        if cur is None or _STATUS_RANK[r["verification"]["status"]] < _STATUS_RANK[cur["verification"]["status"]]:
            best[key] = r
    return sorted(best.values(), key=lambda r: (r["stage"], _clause_sort(r["clause"])))


def _clause_sort(clause: str):
    digits = "".join(ch for ch in clause if ch.isdigit())
    return (int(digits) if digits else 999, clause)


def _report(rules: list[dict], raw_count: int) -> dict:
    counts = {"verified": 0, "verified_relocated": 0, "unverified": 0}
    for r in rules:
        counts[r["verification"]["status"]] += 1
    return {
        "raw_rules_from_model": raw_count,
        "rules_after_dedupe": len(rules),
        "verification": counts,
        "citation_valid_rate": round((counts["verified"] + counts["verified_relocated"]) / len(rules), 3) if rules else None,
        "by_stage": {s: sum(1 for r in rules if r["stage"] == s) for s in (1, 2, 3, 4)},
    }
