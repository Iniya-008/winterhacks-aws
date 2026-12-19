"""Normalise place names written in GRAP documents to canonical area codes."""

from __future__ import annotations

import re

NCR_AREAS = ("DELHI", "GURUGRAM", "FARIDABAD", "GHAZIABAD", "GAUTAM_BUDDH_NAGAR", "SONIPAT", "OTHER_NCR")

AREA_LABELS = {
    "DELHI": "Delhi",
    "GURUGRAM": "Gurugram",
    "FARIDABAD": "Faridabad",
    "GHAZIABAD": "Ghaziabad",
    "GAUTAM_BUDDH_NAGAR": "Noida (Gautam Buddh Nagar)",
    "SONIPAT": "Sonipat",
    "OTHER_NCR": "rest of NCR",
}

# Which government decides "state_decides" actions for each area.
AREA_GOVERNMENT = {
    "DELHI": "the Delhi Government (GNCTD)",
    "GURUGRAM": "the Haryana Government",
    "FARIDABAD": "the Haryana Government",
    "SONIPAT": "the Haryana Government",
    "GHAZIABAD": "the Uttar Pradesh Government",
    "GAUTAM_BUDDH_NAGAR": "the Uttar Pradesh Government",
    "OTHER_NCR": "your state government",
}

_ALIASES = [
    (r"\b(entire|whole|all of( the)?)?\s*ncr\b|national capital region", "NCR"),
    (r"\bgnctd\b|\bdelhi\b|\bnct\b", "DELHI"),
    (r"\bgurugram\b|\bgurgaon\b", "GURUGRAM"),
    (r"\bfaridabad\b", "FARIDABAD"),
    (r"\bghaziabad\b", "GHAZIABAD"),
    (r"\bgautam\s*buddh(a)?\s*nagar\b|\bnoida\b|\bg\.?\s*b\.?\s*nagar\b", "GAUTAM_BUDDH_NAGAR"),
    (r"\bsonipat\b|\bsonepat\b", "SONIPAT"),
]


def normalise(raw: str) -> set[str]:
    """Map one written place to canonical codes. 'NCR' expands to every area."""
    text = (raw or "").lower()
    found: set[str] = set()
    for pattern, code in _ALIASES:
        if re.search(pattern, text):
            found.add(code)
    if "NCR" in found:
        return set(NCR_AREAS)
    return found or {"OTHER_NCR"}


def normalise_all(raw_list) -> set[str]:
    out: set[str] = set()
    for raw in raw_list or []:
        out |= normalise(raw)
    return out
