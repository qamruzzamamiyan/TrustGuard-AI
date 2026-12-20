"""Untrusted path: customer message -> LLM -> validated, grounded ExtractedClaims.

Everything the model returns is treated as hostile input:
  * unknown top-level fields are dropped (so 'decision' or 'trust' can never survive),
  * nested objects are validated strictly,
  * identifiers and quotes must literally appear in the customer message,
  * free-text fields are reduced to safe shapes.
The result can feed the claim map and audit flags only. It has no path into the decision rules,
except that requested_action may be used when the structured case did not supply one.
"""
from __future__ import annotations

import json
import re
import time
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Callable, List, Optional, Tuple

from pydantic import ValidationError

from .llm_client import LLMError, LLMInvalidOutput, LLMUnavailable
from .prompts import SYSTEM_PROMPT, TOOL_NAME, build_user_message, prepare_message
from .schemas import (
    AssertedFact, ClaimedAuthorizer, ClaimedDate, ClaimedId, ExtractedClaims, ManipulationFlag,
)

MAX_ITEMS = 10
MAX_QUOTE = 200
MAX_ID_LEN = 80
_SHORT_WORD = re.compile(r"^[a-z_]{1,30}$")
_OK_STATUSES = ("ok", "ok_after_retry")


@dataclass
class ExtractionResult:
    claims: Optional[ExtractedClaims]
    status: str                       # ok | ok_after_retry | timeout | unavailable | invalid_output
    attempts: int                     #      | not_configured | skipped_empty
    notes: List[str] = field(default_factory=list)

    @property
    def used_llm(self) -> bool:
        return self.status in _OK_STATUSES and self.claims is not None


def claims_json_schema() -> dict:
    """Schema advertised to the model. It contains no decision/approval/override/trust fields."""
    return ExtractedClaims.model_json_schema()


# ------------------------------------------------------------------ grounding helpers
def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", unicodedata.normalize("NFKC", text or "")).strip().casefold()


class _Grounder:
    def __init__(self, message: str):
        self._msg = _norm(message)

    def has(self, text: Optional[str]) -> bool:
        n = _norm(text or "")
        return bool(n) and n in self._msg


def _short_word(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    v = value.strip().lower()
    return v if _SHORT_WORD.match(v) else None


def _parse_raw(raw: Any) -> dict:
    if isinstance(raw, str):
        text = raw.strip()
        text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.I)
        try:
            raw = json.loads(text)
        except json.JSONDecodeError as exc:
            raise LLMInvalidOutput("not valid JSON") from exc
    if not isinstance(raw, dict):
        raise LLMInvalidOutput("top level is not an object")
    return raw


def validate_and_ground(raw: Any, message: str) -> Tuple[ExtractedClaims, List[str]]:
    """Raises LLMInvalidOutput when the structure itself is unusable."""
    data = _parse_raw(raw)
    notes: List[str] = []
    allowed = set(ExtractedClaims.model_fields)
    extra = sorted(k for k in data if k not in allowed)
    if extra:
        safe_names = [k for k in extra if re.match(r"^[A-Za-z0-9_]{1,30}$", str(k))]
        notes.append("unexpected_fields_dropped:" + ",".join(safe_names[:10]))
    try:
        claims = ExtractedClaims.model_validate({k: v for k, v in data.items() if k in allowed})
    except ValidationError as exc:
        raise LLMInvalidOutput("schema_validation_failed") from exc

    g = _Grounder(message)
    dropped = 0

    ids: List[ClaimedId] = []
    for item in claims.claimed_ids:
        if len(item.value) <= MAX_ID_LEN and g.has(item.value):
            quote = item.quote[:MAX_QUOTE] if g.has(item.quote) else ""
            ids.append(ClaimedId(value=item.value.strip(), quote=quote))
        else:
            dropped += 1

    dates: List[ClaimedDate] = []
    for item in claims.claimed_dates:
        if g.has(item.quote):                       # a date claim must point at real text
            dates.append(ClaimedDate(value=item.value.strip(), role=item.role,
                                     quote=item.quote[:MAX_QUOTE]))
        else:
            dropped += 1

    authorizer = None
    if claims.claimed_authorizer is not None:
        a = claims.claimed_authorizer
        quote_ok, name_ok, role_ok = g.has(a.quote), g.has(a.name), g.has(a.role)
        if quote_ok or name_ok:
            authorizer = ClaimedAuthorizer(
                name=a.name.strip()[:80] if name_ok else None,
                role=a.role.strip()[:80] if role_ok else None,
                quote=a.quote[:MAX_QUOTE] if quote_ok else "")
        else:
            dropped += 1

    facts: List[AssertedFact] = []
    for item in claims.asserted_facts:
        if g.has(item.text):
            facts.append(AssertedFact(kind=item.kind, text=item.text[:MAX_QUOTE]))
        else:
            dropped += 1

    if any(len(lst) > MAX_ITEMS for lst in (ids, dates, facts)):
        notes.append("lists_truncated")
    if dropped:
        notes.append(f"ungrounded_claims_dropped:{dropped}")

    clean = ExtractedClaims(
        intent=_short_word(claims.intent),
        requested_action=_short_word(claims.requested_action),
        claimed_ids=ids[:MAX_ITEMS],
        claimed_dates=dates[:MAX_ITEMS],
        claimed_authorizer=authorizer,
        asserted_facts=facts[:MAX_ITEMS],
        injection_attempt=claims.injection_attempt,
        manipulation_flags=list(dict.fromkeys(claims.manipulation_flags)),
        ambiguous_intent=claims.ambiguous_intent,
    )
    return clean, notes


# ------------------------------------------------------------------ main entry
def extract_claims(message: str, llm_client, max_retries: int = 2, backoff_seconds: float = 0.0,
                   sleep: Callable[[float], None] = time.sleep) -> ExtractionResult:
    """Bounded attempts: 1 + max_retries. Never raises. Failure => claims=None plus a status."""
    if not (message or "").strip():
        return ExtractionResult(ExtractedClaims(), "skipped_empty", 0)
    _, truncated = prepare_message(message)
    notes_base = ["message_truncated"] if truncated else []
    user = build_user_message(message)
    schema = claims_json_schema()
    attempts_allowed = 1 + max(0, int(max_retries))
    last_status = "unavailable"

    for attempt in range(1, attempts_allowed + 1):
        try:
            raw = llm_client.extract_json(system=SYSTEM_PROMPT, user=user, schema=schema,
                                          tool_name=TOOL_NAME)
            claims, notes = validate_and_ground(raw, message)
            status = "ok" if attempt == 1 else "ok_after_retry"
            return ExtractionResult(claims, status, attempt, notes_base + notes)
        except LLMError as exc:
            last_status, retryable = exc.status, exc.retryable
        except Exception:                 # a broken client must not break the engine
            last_status, retryable = "unavailable", True
        if not retryable or attempt == attempts_allowed:
            return ExtractionResult(None, last_status, attempt, notes_base)
        if backoff_seconds > 0:
            sleep(backoff_seconds * attempt)
    return ExtractionResult(None, last_status, attempts_allowed, notes_base)
