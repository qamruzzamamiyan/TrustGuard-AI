"""Load, validate and select trusted policies. Runtime LLM output never touches this module."""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import yaml

from .schemas import Policy

SUPPORTED_ACTIONS = {"refund"}  # actions the rules engine knows how to evaluate


def load_raw_policies(path) -> List[dict]:
    data = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return list(data.get("policies", []))


def parse_policies(raw: List[dict]) -> List[Policy]:
    """Strict validation: unknown fields or bad values raise pydantic.ValidationError."""
    return [Policy.model_validate(item) for item in raw]


def load_policies(path) -> List[Policy]:
    return parse_policies(load_raw_policies(path))


@dataclass
class PolicySelection:
    status: str                      # "ok" | "none" | "ambiguous"
    policy: Optional[Policy] = None
    candidate_ids: List[str] = field(default_factory=list)


def select_policy(policies: List[Policy], action: str) -> PolicySelection:
    candidates = [p for p in policies if p.action == action]
    if not candidates:
        return PolicySelection("none")
    top = max(p.priority for p in candidates)
    best = [p for p in candidates if p.priority == top]
    ids = sorted(p.id for p in candidates)
    if len(best) > 1:
        return PolicySelection("ambiguous", None, ids)
    return PolicySelection("ok", best[0], ids)
