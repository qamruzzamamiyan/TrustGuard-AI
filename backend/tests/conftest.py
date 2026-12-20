"""Shared test helpers.

The AI engine is mocked here (httpx.MockTransport) - never in production code.
"""
import json

import httpx
import pymupdf
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.services.ai_engine_client import ExternalAIEngine, build_ai_engine

VALID_MESSAGE = "I bought the headphones on 2 December and they stopped charging. I want a refund."


def good_ai_result(**overrides) -> dict:
    """A valid analysis as the AI engine is expected to return it (test data only)."""
    result = {
        "decision": "REQUEST_INFO",
        "reasonCode": "MISSING-PROOF",
        "explanation": "Policy found; no matching transaction record was supplied.",
        "confidence": 0.75,
        "evidence": [
            {"id": "EVID-001", "sourceType": "policy", "label": "Refund Policy", "excerpt": "Refunds within 30 days."},
            {"id": "EVID-002", "sourceType": "transaction", "label": "Orders export", "excerpt": "Order 88213"},
            {"id": "EVID-003", "sourceType": "customer_claim", "label": "Customer message"},
        ],
        "missingFields": ["proof of defect"],
        "inconsistencies": [],
        "verifiedFacts": [{"statement": "Refunds are allowed within 30 days.", "evidenceId": "EVID-001"}],
        "customerClaims": [{"statement": "Stopped charging", "status": "unverified", "evidenceId": "EVID-003"}],
        "humanReview": {"recommended": True, "reason": "Additional verification required."},
        "stages": [
            {"key": "policy", "status": "verified", "summary": "Policy matched.", "evidenceIds": ["EVID-001"]},
            {"key": "transaction", "status": "unverified", "summary": "No match.", "evidenceIds": ["EVID-002"]},
            {"key": "claim", "status": "unverified", "summary": "Unverified.", "evidenceIds": ["EVID-003"]},
        ],
    }
    result.update(overrides)
    return result


def make_pdf(text: str | None = "Refund policy: 30 days from delivery.") -> bytes:
    """A real PDF. With text=None it has a blank page, like a scan without OCR."""
    doc = pymupdf.open()
    page = doc.new_page()
    if text:
        page.insert_text((72, 72), text)
    data = doc.tobytes()
    doc.close()
    return data


def txt_file(name="policy.txt", text="Refunds are allowed within 30 days of delivery."):
    return (name, text.encode(), "text/plain")


def json_file(name="orders.json", obj=None):
    return (name, json.dumps(obj or {"order": "88213", "total": 149.0}).encode(), "application/json")


def form_data(**overrides) -> dict:
    data = {
        "caseId": "TG-TEST-0001",
        "customerName": "Amara Okafor",
        "requestType": "Refund",
        "customerMessage": VALID_MESSAGE,
    }
    data.update(overrides)
    return {k: v for k, v in data.items() if v is not None}


def upload_files(policy=None, transaction=None, exception=None) -> list:
    """Multipart parts using the exact field names the frontend sends."""
    parts = []
    for field, items in (
        ("policyDocuments", [txt_file()] if policy is None else policy),
        ("transactionRecords", [json_file()] if transaction is None else transaction),
        ("exceptionRegister", exception or []),
    ):
        parts += [(field, item) for item in items]
    return parts


@pytest.fixture
def client_factory(tmp_path):
    """Build apps whose AI engine is answered by ``handler(request) -> httpx.Response``."""
    opened: list[TestClient] = []

    def make(handler=None, *, engine=None, **settings_overrides) -> TestClient:
        values = dict(
            app_env="test",
            database_url=f"sqlite:///{tmp_path / 'test.db'}",
            upload_dir=tmp_path / "uploads",
            ai_engine_url="http://ai-engine.test",
            ai_engine_api_key="test-key",
        )
        values.update(settings_overrides)
        settings = Settings(_env_file=None, **values)
        responder = handler or (lambda request: httpx.Response(200, json=good_ai_result()))
        if engine is not None:
            ai = engine
        elif settings.ai_engine_mode == "external":
            ai = ExternalAIEngine(settings, transport=httpx.MockTransport(responder))
        else:  # mock / disabled modes use the real production factory
            ai = build_ai_engine(settings)
        client = TestClient(create_app(settings, ai_engine=ai))
        client.__enter__()  # runs startup so tables exist
        client.settings = settings
        opened.append(client)
        return client

    yield make
    for client in opened:
        client.__exit__(None, None, None)


@pytest.fixture
def client(client_factory):
    return client_factory()


def analyze(client: TestClient, files=None, **form_overrides):
    return client.post(
        "/api/cases/analyze",
        data=form_data(**form_overrides),
        files=upload_files() if files is None else files,
    )
