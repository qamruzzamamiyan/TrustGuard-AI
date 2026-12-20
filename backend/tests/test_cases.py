import json

import httpx

from tests.conftest import VALID_MESSAGE, analyze, good_ai_result, json_file, txt_file, upload_files

REPORT_KEYS = {
    "caseId", "customerName", "requestType", "decision", "reasonCode", "explanation", "confidence",
    "evidence", "missingFields", "inconsistencies", "verifiedFacts", "customerClaims", "humanReview",
    "stages", "analyzedAt",
}


def test_valid_case_returns_frontend_report_structure(client):
    response = analyze(client)
    assert response.status_code == 200, response.text
    body = response.json()
    assert set(body) == REPORT_KEYS
    assert body["caseId"] == "TG-TEST-0001"
    assert body["customerName"] == "Amara Okafor"
    assert body["requestType"] == "Refund"
    assert body["decision"] == "REQUEST_INFO"
    assert body["analyzedAt"].endswith("Z")
    assert body["evidence"][0] == {"id": "EVID-001", "sourceType": "policy", "label": "Refund Policy", "excerpt": "Refunds within 30 days."}
    assert {s["key"] for s in body["stages"]} == {"policy", "transaction", "claim", "exception"}


def test_missing_exception_stage_is_filled_as_not_provided(client):
    stages = {s["key"]: s for s in analyze(client).json()["stages"]}
    assert stages["exception"]["status"] == "not_provided"
    assert stages["exception"]["evidenceIds"] == []


def test_ai_engine_receives_documents_but_not_customer_name_by_default(client_factory):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200, json=good_ai_result())

    client = client_factory(handler)
    assert analyze(client, files=upload_files(exception=[txt_file("exceptions.txt", "VIP: waived fees")])).status_code == 200
    request = seen[0]
    assert request.url.path == "/analyze"
    assert request.headers["authorization"] == "Bearer test-key"
    payload = json.loads(request.content)
    assert "customerName" not in payload
    assert payload["caseId"] == "TG-TEST-0001"
    assert payload["requestType"] == "Refund"
    assert payload["customerMessage"] == VALID_MESSAGE
    assert payload["policyDocuments"][0]["text"].startswith("Refunds are allowed")
    assert '"order": "88213"' in payload["transactionRecords"][0]["text"]
    assert payload["exceptionRegister"][0]["text"] == "VIP: waived fees"


def test_customer_name_is_sent_only_when_enabled(client_factory):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=good_ai_result())

    analyze(client_factory(handler, ai_engine_send_customer_name=True))
    assert seen[0]["customerName"] == "Amara Okafor"


def test_missing_customer_name(client):
    response = analyze(client, customerName="")
    assert response.status_code == 422
    body = response.json()
    assert "message" in body and body["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == "customerName" for d in body["details"])


def test_invalid_request_type(client):
    response = analyze(client, requestType="Teleportation")
    assert response.status_code == 422
    assert any(d["field"] == "requestType" for d in response.json()["details"])


def test_customer_message_too_short(client):
    response = analyze(client, customerMessage="too short")
    assert response.status_code == 422
    assert any(d["field"] == "customerMessage" for d in response.json()["details"])


def test_invalid_case_id(client):
    response = analyze(client, caseId="bad id!")
    assert response.status_code == 422
    assert any(d["field"] == "caseId" for d in response.json()["details"])


def test_all_validation_problems_are_reported_together(client):
    response = analyze(client, files=[], customerName="", requestType=None)
    fields = {d["field"] for d in response.json()["details"]}
    assert {"customerName", "requestType", "policyDocuments", "transactionRecords"} <= fields


def test_case_id_is_generated_when_empty(client):
    response = analyze(client, caseId="")
    assert response.status_code == 200
    assert response.json()["caseId"].startswith("TG-")


def test_resubmitting_an_analyzed_case_is_rejected(client):
    assert analyze(client).status_code == 200
    response = analyze(client)
    assert response.status_code == 409
    assert response.json()["code"] == "CASE_ALREADY_EXISTS"


def test_retry_after_ai_failure_succeeds_and_case_is_pending_meanwhile(client_factory):
    calls = {"n": 0}

    def flaky(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(503)
        return httpx.Response(200, json=good_ai_result())

    client = client_factory(flaky)
    assert analyze(client).status_code == 503
    listed = client.get("/api/cases").json()["cases"]
    assert listed[0]["id"] == "TG-TEST-0001" and listed[0]["status"] == "PENDING"
    assert analyze(client).status_code == 200  # same submission, retried
    assert client.get("/api/cases").json()["cases"][0]["status"] == "REQUEST_INFO"
    assert client.get("/api/cases").json()["total"] == 1


def test_case_history_matches_frontend_contract(client):
    analyze(client, caseId="TG-TEST-0001")
    analyze(client, caseId="TG-TEST-0002", customerName="Lukas Brandt")
    body = client.get("/api/cases").json()
    assert body["total"] == 2
    first = body["cases"][0]
    assert set(first) == {"id", "customerName", "requestType", "status", "date", "reasonCode"}
    assert first["id"] == "TG-TEST-0002"  # newest first
    assert first["status"] == "REQUEST_INFO" and first["reasonCode"] == "MISSING-PROOF"
    assert first["date"].endswith("Z")


def test_case_history_pagination(client):
    for i in range(3):
        analyze(client, caseId=f"TG-PAGE-{i}")
    page = client.get("/api/cases", params={"limit": 2, "offset": 1}).json()
    assert page["total"] == 3 and len(page["cases"]) == 2
    assert [c["id"] for c in page["cases"]] == ["TG-PAGE-1", "TG-PAGE-0"]
    assert client.get("/api/cases", params={"limit": 0}).status_code == 422


def test_empty_history(client):
    assert client.get("/api/cases").json()["cases"] == []


def test_validation_errors_use_the_message_key_the_frontend_reads(client):
    response = client.post("/api/cases/analyze", data={"caseId": "x"})
    assert response.status_code == 422
    assert isinstance(response.json()["message"], str) and response.json()["message"]
    assert client.get("/api/nope").json()["message"]
