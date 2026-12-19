"""Code checks every model output before it can drive a decision.

1. Schema: the object must match the JSON schema.
2. Quote: the quote must appear in the cited lines (after whitespace/quote
   normalisation). If it appears elsewhere on the page, we fix the line numbers
   and mark it relocated. If it appears nowhere, the item is 'unverified' and
   the engine ignores it.
3. Consistency: category-specific fields must be present only for their category;
   an "obligation: mandatory" whose quote contains 'may' is flagged.
"""

from __future__ import annotations

import re
import unicodedata

from jsonschema import Draft202012Validator

from . import resource_json
from .doctext import Document

_RULE_VALIDATOR = Draft202012Validator(resource_json("schemas", "rule.schema.json"))
_ORDER_VALIDATOR = Draft202012Validator(resource_json("schemas", "order.schema.json"))

_TRANSLATE = str.maketrans({
    "\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"',
    "\u2013": "-", "\u2014": "-", "\u2012": "-", "\u2212": "-", "\u00a0": " ",
})


def norm(text: str) -> str:
    t = unicodedata.normalize("NFKC", text or "").translate(_TRANSLATE).lower()
    t = re.sub(r"-\s*\n\s*", "", t)          # join words hyphenated across lines
    t = re.sub(r"\s+", " ", t)
    t = re.sub(r"\s*([.,;:()\-/])\s*", r"\1", t)  # spacing around punctuation varies between extractors
    return t.strip()


def schema_errors(obj: dict, kind: str) -> list[str]:
    validator = _RULE_VALIDATOR if kind == "rule" else _ORDER_VALIDATOR
    return [f"{'/'.join(map(str, e.path)) or '(root)'}: {e.message}" for e in validator.iter_errors(obj)]


def _span_text(doc: Document, page_no: int, start: int, end: int) -> str:
    page = doc.page(page_no)
    if not page:
        return ""
    lo = max(1, start - 1)
    hi = min(len(page.lines), end + 1)
    return "\n".join(page.lines[lo - 1:hi])


def locate_quote(doc: Document, quote: str) -> tuple[int, int, int] | None:
    """Find the quote anywhere in the document. Returns (page, line_start, line_end)."""
    q = norm(quote)
    if not q:
        return None
    for page in doc.pages:
        n = len(page.lines)
        for i in range(n):
            acc = ""
            for j in range(i, min(n, i + 12)):
                acc = (acc + "\n" + page.lines[j]) if acc else page.lines[j]
                normed = norm(acc)
                if q in normed:
                    start = i  # tighten: drop leading lines the quote doesn't need
                    while start < j and q in norm("\n".join(page.lines[start + 1:j + 1])):
                        start += 1
                    return page.number, start + 1, j + 1
                if len(normed) > len(q) + 400:
                    break
    return None


def verify_source(doc: Document, source: dict) -> dict:
    """Returns a verification record and may correct source line numbers in place."""
    notes: list[str] = []
    quote = source.get("quote", "")
    cited = _span_text(doc, source.get("page", 0), source.get("line_start", 0), source.get("line_end", 0))
    if quote and norm(quote) in norm(cited):
        return {"status": "verified", "notes": notes}
    found = locate_quote(doc, quote)
    if found:
        page, start, end = found
        notes.append(f"The model cited page {source.get('page')}, line {source.get('line_start')}; code found the quote elsewhere and corrected it")
        source.update({"page": page, "line_start": start, "line_end": end})
        return {"status": "verified_relocated", "notes": notes}
    notes.append("Code could not find this quote anywhere in the document")
    return {"status": "unverified", "notes": notes}


_CATEGORY_FIELD = {"school": "school", "vehicle": "vehicle", "work": "work"}


def verify_rule(doc: Document, rule: dict) -> dict:
    rule = dict(rule)
    for key in ("school", "vehicle", "work"):
        rule.setdefault(key, None)
    errors = schema_errors({k: v for k, v in rule.items() if k not in ("rule_id", "verification")}, "rule")
    record = verify_source(doc, rule["source"]) if not errors else {"status": "unverified", "notes": []}
    record["notes"] = errors + record["notes"]
    if errors:
        record["status"] = "unverified"

    # Consistency checks: these don't reject the rule but are reported.
    needed = _CATEGORY_FIELD.get(rule.get("category"))
    if needed and not rule.get(needed):
        record["notes"].append(f"Marked as a {rule['category']} rule but missing its {needed} details, so code can't match it to anyone")
        record["status"] = "unverified"
    q = norm(rule.get("source", {}).get("quote", ""))
    if rule.get("obligation") == "mandatory" and re.search(r"\bmay\b|take a decision|if required|may consider", q):
        record["notes"].append("The model said 'required', but the quote leaves it to a government, so code downgraded it to 'not decided yet'")
        rule["obligation"] = "state_decides"

    rule["rule_id"] = f"S{rule.get('stage')}-C{re.sub(r'[^0-9A-Za-z.()-]', '', str(rule.get('clause', '')))}"
    rule["verification"] = record
    return rule


def verify_order(doc: Document, order: dict) -> dict:
    order = dict(order)
    errors = schema_errors({k: v for k, v in order.items() if k != "order_id"}, "order")
    order["verification"] = {"schema_errors": errors}
    for action in order.get("actions", []):
        action["verification"] = verify_source(doc, action.get("source", {})) if not errors else {"status": "unverified", "notes": errors}
    return order
