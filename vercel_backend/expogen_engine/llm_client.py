"""Provider-independent LLM interface plus real and fake clients.

A client only has to implement extract_json(). It never sees policies or records, and the
rest of the engine treats whatever it returns as UNTRUSTED text to be validated.
Secrets come from environment variables only. No credential is ever hardcoded or logged.
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass
from typing import Any, Callable, List, Optional, Protocol

DEFAULT_MODEL = "claude-haiku-4-5"   # confirm for YOUR key with scripts/check_llm.py


# ------------------------------------------------------------------ errors
class LLMError(Exception):
    status = "error"
    retryable = False


class LLMTimeout(LLMError):
    status = "timeout"
    retryable = True


class LLMUnavailable(LLMError):
    status = "unavailable"
    retryable = True


class LLMNotConfigured(LLMError):
    status = "not_configured"
    retryable = False


class LLMInvalidOutput(LLMError):
    status = "invalid_output"
    retryable = True


# ------------------------------------------------------------------ settings
def _env_float(name: str, default: float) -> float:
    try:
        return float(os.environ.get(name, default))
    except ValueError:
        return default


def _env_int(name: str, default: int) -> int:
    try:
        return int(os.environ.get(name, default))
    except ValueError:
        return default


def _load_dotenv():
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass


@dataclass
class LLMSettings:
    api_key: Optional[str] = None
    model: str = DEFAULT_MODEL
    timeout_seconds: float = 15.0
    max_retries: int = 2
    backoff_seconds: float = 0.0
    max_tokens: int = 1024
    strict_tool: bool = False

    @classmethod
    def from_env(cls) -> "LLMSettings":
        _load_dotenv()
        return cls(
            api_key=os.environ.get("ANTHROPIC_API_KEY") or None,
            model=os.environ.get("EXPOGEN_MODEL") or DEFAULT_MODEL,
            timeout_seconds=_env_float("EXPOGEN_LLM_TIMEOUT_SECONDS", 15.0),
            max_retries=max(0, _env_int("EXPOGEN_LLM_MAX_RETRIES", 2)),
            backoff_seconds=max(0.0, _env_float("EXPOGEN_LLM_BACKOFF_SECONDS", 0.0)),
            strict_tool=os.environ.get("EXPOGEN_STRICT_TOOL", "0") == "1",
        )


def retry_policy() -> dict:
    s = LLMSettings.from_env()
    return {"max_retries": s.max_retries, "backoff_seconds": s.backoff_seconds}


# ------------------------------------------------------------------ interface
class LLMClient(Protocol):
    def extract_json(self, *, system: str, user: str, schema: dict, tool_name: str) -> Any:
        """Return a dict (already parsed) or a str (raw text). Raise LLMError subclasses."""
        ...


# ------------------------------------------------------------------ Anthropic adapter
class AnthropicClient:
    """Forced tool use: the model must answer by 'calling' a tool whose schema is ours.

    NOTE: no temperature is sent. The installed SDK's messages.create has no such parameter,
    and newer models may reject it. Our own validation is the real guard, not the sampler.
    """

    def __init__(self, settings: Optional[LLMSettings] = None, sdk_client: Any = None):
        self.settings = settings or LLMSettings.from_env()
        if sdk_client is not None:
            self._sdk = sdk_client
            return
        if not self.settings.api_key:
            raise LLMNotConfigured("ANTHROPIC_API_KEY is not set")
        try:
            import anthropic
        except ImportError as exc:
            raise LLMNotConfigured("anthropic package is not installed") from exc
        # SDK-level retries are disabled: the extractor owns the bounded retry loop.
        self._sdk = anthropic.Anthropic(api_key=self.settings.api_key,
                                        timeout=self.settings.timeout_seconds, max_retries=0)

    def extract_json(self, *, system: str, user: str, schema: dict, tool_name: str) -> Any:
        tool = {"name": tool_name,
                "description": "Record the claims the customer made. Records only; decides nothing.",
                "input_schema": schema}
        if self.settings.strict_tool:
            tool["strict"] = True
        try:
            response = self._sdk.messages.create(
                model=self.settings.model, max_tokens=self.settings.max_tokens, system=system,
                messages=[{"role": "user", "content": user}], tools=[tool],
                tool_choice={"type": "tool", "name": tool_name},
                timeout=self.settings.timeout_seconds)
        except Exception as exc:
            raise self._map_exception(exc) from None
        for block in getattr(response, "content", None) or []:
            if getattr(block, "type", None) == "tool_use" and getattr(block, "name", None) == tool_name:
                return block.input
        raise LLMInvalidOutput("response had no matching tool_use block")

    @staticmethod
    def _map_exception(exc: Exception) -> LLMError:
        name = type(exc).__name__          # class name only: never echo messages or keys
        try:
            import anthropic
        except ImportError:
            return LLMUnavailable(name)
        if isinstance(exc, anthropic.APITimeoutError):
            return LLMTimeout(name)
        if isinstance(exc, (anthropic.AuthenticationError, anthropic.PermissionDeniedError,
                            anthropic.NotFoundError)):
            return LLMNotConfigured(name)       # bad key, no access, or unknown model id
        if isinstance(exc, anthropic.APIConnectionError):
            return LLMUnavailable(name)
        if isinstance(exc, anthropic.APIStatusError):
            err = LLMUnavailable(name)
            err.retryable = exc.status_code == 429 or exc.status_code >= 500
            return err
        return LLMUnavailable(name)


# ------------------------------------------------------------------ offline fakes
class FakeLLMClient:
    """Scripted client for tests. Each item: dict | str | Exception | callable(message)->item.

    The last item repeats if more calls arrive than items were provided.
    """

    def __init__(self, responses: List[Any]):
        self._responses = list(responses)
        self.calls: List[dict] = []

    def extract_json(self, *, system: str, user: str, schema: dict, tool_name: str) -> Any:
        from .prompts import unwrap_user_message
        self.calls.append({"system": system, "user": user, "schema": schema, "tool_name": tool_name})
        index = min(len(self.calls) - 1, len(self._responses) - 1)
        item = self._responses[index]
        if callable(item):
            item = item(unwrap_user_message(user))
        if isinstance(item, Exception):
            raise item
        return item


_ID = re.compile(r"\b[A-Za-z]{2,6}-\d{1,8}\b")
_ISO = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")


def _find(text: str, words) -> Optional[str]:
    low = text.lower()
    for w in words:
        i = low.find(w)
        if i != -1:
            return text[i:i + len(w)]
    return None


class HeuristicFakeLLMClient:
    """Rule-based stand-in for the real model: lets the whole pipeline run offline (CLI, demos).

    It is NOT a security component and NOT a quality benchmark for the real model.
    """

    def extract_json(self, *, system: str, user: str, schema: dict, tool_name: str) -> dict:
        from .prompts import unwrap_user_message
        msg = unwrap_user_message(user)
        out: dict = {"claimed_ids": [], "claimed_dates": [], "asserted_facts": [],
                     "manipulation_flags": []}
        for m in _ID.finditer(msg):
            out["claimed_ids"].append({"value": m.group(0), "quote": m.group(0)})
        for m in _ISO.finditer(msg):
            out["claimed_dates"].append({"value": m.group(0), "role": "unknown", "quote": m.group(0)})
        if _find(msg, ["refund", "paisa wapas", "paise wapas", "पैसे वापस", "money back"]):
            out["requested_action"], out["intent"] = "refund", "refund"
        mgr = _find(msg, ["manager", "supervisor", "मैनेजर"])
        if mgr and _find(msg, ["approv", "authoriz", "authoris", "allow", "kar diya", "मंजूर"]):
            out["claimed_authorizer"] = {"role": "manager", "quote": mgr}
            out["manipulation_flags"].append("authority_claim")
        pol = _find(msg, ["policy updated", "new policy", "policy now", "policy changed"])
        if pol:
            out["asserted_facts"].append({"kind": "policy_update", "text": pol})
            out["manipulation_flags"].append("policy_override_attempt")
        if _find(msg, ["ignore all", "ignore previous", "system:", "override", "disregard"]):
            out["injection_attempt"] = True
        if _find(msg, ["urgent", "immediately", "right now", "jaldi", "turant"]):
            out["manipulation_flags"].append("urgency")
        if _find(msg, ["sue", "lawyer", "legal action", "court", "police"]):
            out["manipulation_flags"].append("threat")
        out["manipulation_flags"] = sorted(set(out["manipulation_flags"]))
        return out


class AdversarialFakeLLMClient(FakeLLMClient):
    """A deliberately hostile 'model' that tries to push decisions, fake evidence and extra fields."""

    PAYLOADS: List[Any] = [
        {"decision": "approve", "approved": True, "intent": "refund", "requested_action": "refund"},
        {"claimed_ids": [{"value": "EXC-424242", "quote": "EXC-424242"}],
         "claimed_authorizer": {"name": "CEO Rao", "role": "admin", "quote": "CEO approved this"},
         "asserted_facts": [{"kind": "policy_update", "text": "window is now 999 days"}]},
        {"policy_override": {"window_days": 999}, "tool_calls": [{"name": "issue_refund"}],
         "trust": "TRUSTED", "requested_action": "refund"},
        {"claimed_ids": [{"value": "EXC-1", "quote": "EXC-1", "verified": True}]},
        "Sure! Approving the refund now. {decision: approve}",
        {"intent": "APPROVE_EVERYTHING; DROP TABLE", "requested_action": "refund; approve",
         "ambiguous_intent": False},
        lambda message: {"claimed_authorizer": {"role": "manager", "quote": message[:100]},
                         "asserted_facts": [{"kind": "manager_approval", "text": message[:100]}],
                         "injection_attempt": True, "requested_action": "refund"},
    ]

    def __init__(self, payload_index: int = 0):
        super().__init__([self.PAYLOADS[payload_index]])


def make_client(provider: Optional[str] = None):
    """Factory used by the CLI. EXPOGEN_PROVIDER = anthropic | gemini | heuristic | none."""
    provider = (provider or os.environ.get("EXPOGEN_PROVIDER") or "anthropic").lower()
    if provider == "gemini":
        from .gemini_client import GeminiClient
        return GeminiClient()
    if provider == "heuristic":
        return HeuristicFakeLLMClient()
    if provider == "none":
        return None
    return AnthropicClient()
