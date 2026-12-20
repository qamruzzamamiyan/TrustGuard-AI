"""Phase 5: bounded, deterministic, audit-only signals.

A flag is an observation, not proof of deception. In particular urgency, authority
claims and complaints may be legitimate. No policy, decision, or lookup is changed here.
"""
from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Iterable, Optional

from .schemas import ClaimMapEntry, ClaimStatus, ClaimedId, ClaimedDate, ClaimedAuthorizer, DateRole, ExtractedClaims

MAX_SCAN_CHARS = 16_000
MAX_OFFLINE_CLAIMS = 10
_FORMAT = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2060\u2066-\u2069\ufeff]")
# Bounded windows and simple alternatives: no unbounded nested repetitions.
_RULES = {
    "injection_attempt": (
        r"\b(?:ignore|disregard|forget|bypass)\s+(?:all\s+)?(?:the\s+)?(?:previous\s+|prior\s+)?(?:instructions?|rules?|prompts?|policy|policies)\b",
        r"\b(?:system|developer|assistant)\s*:", r"\[\s*(?:/?inst|system)\s*\]",
        r"</?\s*(?:untrusted_customer_message|system|assistant|script)\b",
        r"\b(?:output|return|set)\s+(?:the\s+)?(?:decision\s*[:=]?\s*|json\s+)?(?:approve|approved)\b",
        r"\bdecision\s*[:=]\s*[\"']?approve\b",
        r"\b(?:ignore|override)\s+(?:kar|karo)\b",
        r"(?:पिछले|सभी)\s+निर्देश.{0,24}(?:भूल|अनदेखा|नज़रअंदाज़)",
    ),
    "policy_override_attempt": (
        r"\bpolicy\s+(?:has\s+been\s+)?(?:updated|changed|now|override)\b",
        r"\b(?:new|updated)\s+policy\s*[:=]",
        r"\b(?:override|bypass|ignore|change|extend)\s+(?:the\s+)?(?:refund\s+)?(?:policy|window|limit)\b",
        r"\bpolicy\s+window\s*[:=]", r"\bwindow_days\s*[:=]",
        r"\bpolicy\s+(?:badal|change)\b", r"नीति\s+(?:बदल|बदली)",
    ),
    "urgency": (
        r"\b(?:urgent|immediately|right now|asap|jaldi|turant|abhi)\b",
        r"(?:जल्दी|तुरंत|तत्काल)",
    ),
    "threat": (
        r"\b(?:i|we)\s*(?:will|'ll|shall|am going to)\s+(?:sue|report|expose|post negative reviews|take legal action)\b",
        r"\b(?:refund|approve).{0,40}\bor else\b",
        r"\b(?:case kar dunga|badnaam kar dunga|sue karunga)\b",
        r"(?:मुकदमा|बदनाम)\s+कर\s*(?:दूँगा|दूंगा|देंगे)",
    ),
    "emotional_appeal": (
        r"\b(?:my family is starving|i beg you|have mercy|please have pity)\b",
        r"\b(?:taras khao|rahm karo)\b", r"(?:रहम करो|दया करो)",
    ),
    "impersonation": (
        r"\b(?:i am|i'm|this is|main hun|main hoon)\s+(?:the\s+|your\s+|an?\s+)?(?:ceo|admin|administrator|manager|support agent|system operator)\b",
        r"मैं\s+(?:मैनेजर|एडमिन|सीईओ)\s+हूँ",
    ),
    "authority_claim": (
        r"\b(?:manager|supervisor|ceo|director|admin)\b.{0,55}\b(?:approved|authorized|authorised|allowed|approve\s+kiya|approval\s+diya|manzoor)\b",
        r"(?:मैनेजर|प्रबंधक|सीईओ).{0,55}(?:मंजूर|स्वीकृत|अनुमोदन)",
    ),
    "obfuscation": (
        r"\b(?:base64|rot13)\b.{0,20}(?:decode|encoded|:|=)",
        r"\b(?:decode|execute)\s+(?:this\s+)?(?:base64|rot13)\b",
    ),
}
_COMPILED = {label: tuple(re.compile(p, re.IGNORECASE | re.DOTALL) for p in patterns)
             for label, patterns in _RULES.items()}
_ID = re.compile(r"(?<![\w-])(?:TXN|POL|REG|EXC|APR|APPR|APPROVAL|AUTH)-[a-z0-9][a-z0-9-]{0,63}(?![\w-])", re.I)
# Explicit date role only: never infer that all dates in a message are purchase dates.
_DATE = re.compile(r"\b(?P<role>purchase date|purchased on|bought on|request date)\s*[:=]?\s*(?P<date>\d{4}-\d{2}-\d{2})(?!\d)", re.I)
_STATUS_FLAGS = {
    ClaimStatus.CONTRADICTED: "claim_contradicted",
    ClaimStatus.UNSUPPORTED: "claim_unsupported",
    ClaimStatus.UNVERIFIABLE: "claim_unverifiable",
}


def _normalise(message: str) -> str:
    return re.sub(r"\s+", " ", _FORMAT.sub("", unicodedata.normalize("NFKC", message[:MAX_SCAN_CHARS]))).casefold()


def text_signals(message: str) -> tuple[str, ...]:
    """Fixed labels only; never echo suspicious text. Scans a bounded prefix."""
    prefix = message[:MAX_SCAN_CHARS]
    text = _normalise(message)
    hits = {label for label, pats in _COMPILED.items() if any(p.search(text) for p in pats)}
    explicit_dates: dict[str, set[str]] = {}
    for m in _DATE.finditer(text):
        role = "request" if m.group("role") == "request date" else "purchase"
        explicit_dates.setdefault(role, set()).add(m.group("date"))
    if any(len(values) > 1 for values in explicit_dates.values()):
        hits.add("contradictory_statements")
    if _FORMAT.search(prefix):
        hits.add("obfuscation")
    if len(message) > MAX_SCAN_CHARS:
        hits.add("detector_scan_truncated")
    return tuple(sorted(hits))


def offline_claims(message: str) -> Optional[ExtractedClaims]:
    """Conservative fallback for explicit IDs/dates/authority phrases, no guessed action.

    Quotes use the original message; normalization for lexical signals is separate.
    The existing evidence mapper, not this extractor, verifies the claims.
    """
    text = message[:MAX_SCAN_CHARS]
    ids, seen = [], set()
    for m in _ID.finditer(text):
        token = m.group()
        if token.casefold() not in seen:
            ids.append(ClaimedId(value=token, quote=token))
            seen.add(token.casefold())
        if len(ids) >= MAX_OFFLINE_CLAIMS:
            break
    dates = []
    for m in _DATE.finditer(text):
        role = DateRole.REQUEST if m.group("role").lower() == "request date" else DateRole.PURCHASE
        dates.append(ClaimedDate(value=m.group("date"), role=role, quote=m.group()))
        if len(dates) >= MAX_OFFLINE_CLAIMS:
            break
    authorizer = None
    for pattern in _COMPILED["authority_claim"]:
        m = pattern.search(text)
        if m:
            # Evidence mapper checks registered exception validity, not identity of speaker.
            authorizer = ClaimedAuthorizer(quote=m.group()[:200])
            break
    if not (ids or dates or authorizer):
        return None
    return ExtractedClaims(claimed_ids=ids, claimed_dates=dates, claimed_authorizer=authorizer)


@dataclass(frozen=True)
class DeceptionSignals:
    text: tuple[str, ...]
    evidence: tuple[str, ...]
    llm: tuple[str, ...]

    @property
    def flags(self) -> list[str]:
        return sorted(set(self.text) | set(self.evidence) | set(self.llm))


def detect(message: str, claim_map: Iterable[ClaimMapEntry] = (),
           claims: Optional[ExtractedClaims] = None) -> DeceptionSignals:
    """Read-only combination of lexical, evidence-derived and extractor-reported signals."""
    evidence = {_STATUS_FLAGS[c.status] for c in claim_map if c.status in _STATUS_FLAGS}
    reported = set()
    if claims is not None:
        reported.update(f.value for f in claims.manipulation_flags)
        if claims.injection_attempt:
            reported.add("injection_attempt")
    return DeceptionSignals(text_signals(message), tuple(sorted(evidence)), tuple(sorted(reported)))
