"""Gemini REST adapter. Only bounded, untrusted customer text is sent."""
from __future__ import annotations

import os
import re
from pathlib import Path
import httpx
from dotenv import load_dotenv

from .llm_client import LLMError, LLMInvalidOutput, LLMNotConfigured, LLMTimeout, LLMUnavailable

DEFAULT_GEMINI_MODEL = "gemini-3.1-flash-lite"
API_ROOT = "https://generativelanguage.googleapis.com/v1beta"


def load_configuration():
    # Explicit project root; do not search parent directories for unrelated keys.
    load_dotenv(Path(__file__).resolve().parent.parent / ".env", override=False)


def gemini_model():
    return os.getenv("GEMINI_MODEL", DEFAULT_GEMINI_MODEL).strip()


def selected_provider():
    load_configuration()
    return os.getenv("EXPOGEN_PROVIDER", "none").strip().lower()


def _schema_for_gemini(schema):
    """Inline Pydantic references, omit defaults, require all returned fields."""
    defs = schema.get("$defs", {})
    def clean(node):
        if isinstance(node, list):
            return [clean(x) for x in node]
        if not isinstance(node, dict):
            return node
        if "$ref" in node:
            return clean(defs[node["$ref"].split("/")[-1]])
        result = {k: clean(v) for k, v in node.items() if k not in ("$defs", "default", "title")}
        if result.get("type") == "object":
            result["required"] = list(result["properties"])
        return result
    return clean(schema)


class GeminiClient:
    def __init__(self, *, api_key=None, model=None, transport=None):
        load_configuration()
        self.api_key = api_key if api_key is not None else os.getenv("GEMINI_API_KEY", "")
        self.model = model or gemini_model()
        self.transport = transport
        try:
            self.timeout = min(25.0, max(1.0, float(os.getenv("EXPOGEN_LLM_TIMEOUT_SECONDS", "15"))))
        except ValueError:
            self.timeout = 15.0

    def extract_json(self, *, system, user, schema, tool_name):
        if not self.api_key:
            raise LLMNotConfigured("Gemini API key not configured")
        if not re.fullmatch(r"gemini-[a-zA-Z0-9._-]+", self.model):
            raise LLMNotConfigured("Invalid Gemini model identifier")
        instruction = system.replace(f"using the\n{tool_name} tool", "using the supplied JSON schema").replace(
            "Respond ONLY by calling the tool. No other text.", "Respond ONLY with the structured JSON object. No other text.")
        payload = {
            "systemInstruction": {"parts": [{"text": instruction}]},
            "contents": [{"role": "user", "parts": [{"text": user}]}],
            "generationConfig": {"responseMimeType": "application/json",
                                 "responseJsonSchema": _schema_for_gemini(schema),
                                 "maxOutputTokens": 4096},
        }
        try:
            with httpx.Client(timeout=self.timeout, transport=self.transport, follow_redirects=False) as client:
                response = client.post(f"{API_ROOT}/models/{self.model}:generateContent",
                                       headers={"x-goog-api-key": self.api_key}, json=payload)
        except httpx.TimeoutException:
            raise LLMTimeout("Gemini request timed out") from None
        except httpx.HTTPError:
            raise LLMUnavailable("Gemini connection failed") from None
        if response.status_code in (401, 403, 404):
            raise LLMNotConfigured("Gemini key or model unavailable")
        if response.status_code != 200:
            error = LLMUnavailable(f"Gemini HTTP {response.status_code}")
            error.retryable = response.status_code == 429 or response.status_code >= 500
            raise error
        try:
            candidate = response.json()["candidates"][0]
            if candidate.get("finishReason") != "STOP":
                raise ValueError("Incomplete response")
            text = "".join(part.get("text", "") for part in candidate["content"]["parts"]
                           if not part.get("thought", False))
            if not text.strip() or len(text) > 100_000:
                raise ValueError("Missing or oversized response")
            return text
        except (ValueError, KeyError, IndexError, TypeError, AttributeError):
            raise LLMInvalidOutput("Gemini response did not contain complete JSON") from None
