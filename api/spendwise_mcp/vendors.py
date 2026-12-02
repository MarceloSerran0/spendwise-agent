"""Vendor risk checks with fuzzy name matching.

AI invoice extraction never returns the exact vendor name stored in the
master data ("Bella Cucina Ristorante" vs "Bella Cucina Restaurant",
"SHADOW SUPPLIES LTD" vs "Shadow Supplies Ltd"). This module normalizes
names and scores similarity so the agent can still find the right vendor.
"""

from __future__ import annotations

import json
import re
import unicodedata
from dataclasses import dataclass
from difflib import SequenceMatcher
from functools import lru_cache
from pathlib import Path

DATA_FILE = Path(__file__).parent / "data" / "vendors.json"

# Legal suffixes and generic words that add noise to the comparison.
_NOISE_WORDS = {
    "ltd", "ltda", "limited", "inc", "llc", "corp", "co", "sa", "srl", "spa",
    "gmbh", "plc", "the", "company",
}

# Minimum score (0-1) to accept a match.
MATCH_THRESHOLD = 0.75


@dataclass(frozen=True)
class Vendor:
    name: str
    tax_id: str
    country: str
    is_blocked: bool
    risk_level: str
    reason: str = ""


def normalize(name: str) -> str:
    """Lowercase, strip accents and punctuation, drop legal suffixes."""
    text = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode()
    text = text.lower().replace(".", "")  # "S.A." -> "sa", "Ltda." -> "ltda"
    text = re.sub(r"[^a-z0-9 ]", " ", text)
    tokens = [t for t in text.split() if t not in _NOISE_WORDS]
    return " ".join(tokens)


def similarity(a: str, b: str) -> float:
    """Blend character similarity with word overlap, both on normalized names."""
    na, nb = normalize(a), normalize(b)
    if not na or not nb:
        return 0.0
    if na == nb:
        return 1.0
    char_score = SequenceMatcher(None, na, nb).ratio()
    ta, tb = set(na.split()), set(nb.split())
    token_score = len(ta & tb) / max(len(ta), len(tb))
    score = 0.6 * char_score + 0.4 * token_score
    # A shortened name ("QuickCash" for "QuickCash Traders") is still a strong
    # signal, as long as the shared words are long enough not to be generic.
    shorter, longer = (ta, tb) if len(ta) <= len(tb) else (tb, ta)
    if shorter <= longer and sum(len(t) for t in shorter) >= 6:
        score = max(score, 0.85)
    return round(score, 3)


@lru_cache(maxsize=1)
def load_vendors() -> tuple[Vendor, ...]:
    raw = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    return tuple(Vendor(**item) for item in raw)


def find_vendor(name: str) -> tuple[Vendor | None, float]:
    """Return the best matching vendor and its score, or (None, best_score)."""
    best: Vendor | None = None
    best_score = 0.0
    for vendor in load_vendors():
        score = similarity(name, vendor.name)
        if score > best_score:
            best, best_score = vendor, score
    if best_score < MATCH_THRESHOLD:
        return None, best_score
    return best, best_score


def check_vendor_risk(vendor_name: str) -> dict:
    """Look up a vendor by (possibly imperfect) name and report its risk."""
    if not vendor_name or not vendor_name.strip():
        raise ValueError("vendor_name is required")

    vendor, score = find_vendor(vendor_name)
    if vendor is None:
        return {
            "input_name": vendor_name,
            "matched": False,
            "match_score": score,
            "is_blocked": False,
            "risk_level": "Unknown",
            "reason": "Vendor not found in the approved vendor list. Manual review recommended.",
        }

    if vendor.is_blocked:
        reason = vendor.reason or "Vendor is blocked."
    elif vendor.risk_level == "High":
        reason = "Vendor is high risk."
    elif vendor.risk_level == "Medium":
        reason = "Vendor is medium risk. Check the invoice details."
    else:
        reason = "Vendor is approved and low risk."

    return {
        "input_name": vendor_name,
        "matched": True,
        "matched_name": vendor.name,
        "match_score": score,
        "country": vendor.country,
        "is_blocked": vendor.is_blocked,
        "risk_level": vendor.risk_level,
        "reason": reason,
    }
