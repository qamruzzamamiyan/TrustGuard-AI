import httpx
import pytest
from pydantic import ValidationError

from app.config import Settings
from app.models import Case, Report
from tests.conftest import analyze, good_ai_result, txt_file, upload_files


def test_report_is_stored_and_retrievable(client):
    created = analyze(client).json()
    fetched = client.get("/api/cases/TG-TEST-0001/report")
    assert fetched.status_code == 200
    assert fetched.json() == created


def test_report_has_exact_frontend_value_conventions(client):
    body = analyze(client).json()
    assert body["decision"] in {"APPROVE", "REJECT", "REQUEST_INFO", "ESCALATE"}
    assert all(s["status"] in {"verified", "unverified", "contradicted", "not_provided", "error"} for s in body["stages"])
    assert all(e["sourceType"] in {"policy", "transaction", "exception", "customer_claim"} for e in body["evidence"])
    assert isinstance(body["humanReview"]["recommended"], bool)
    assert 0 <= body["confidence"] <= 1


def test_report_survives_backend_restart(client_factory):
    created = analyze(client_factory()).json()
    restarted = client_factory()  # new app, same database file
    assert restarted.get("/api/cases/TG-TEST-0001/report").json() == created
    assert restarted.get("/api/cases").json()["total"] == 1


def test_report_rows_are_persisted(client):
    analyze(client)
    with client.app.state.session_factory() as db:
        report = db.query(Report).one()
        assert report.engine_mode == "external"
        assert [e.evidence_id for e in report.evidence] == ["EVID-001", "EVID-002", "EVID-003"]
        assert db.query(Case).one().status == "REQUEST_INFO"


def test_unknown_case_id_returns_404(client):
    response = client.get("/api/cases/DOES-NOT-EXIST/report")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "CASE_NOT_FOUND" and "DOES-NOT-EXIST" in body["message"]


def test_case_without_report_returns_404(client_factory):
    client = client_factory(lambda r: httpx.Response(503))
    analyze(client)
    response = client.get("/api/cases/TG-TEST-0001/report")
    assert response.status_code == 404 and response.json()["code"] == "REPORT_NOT_FOUND"


# ---- AI engine failure handling ---------------------------------------------------

def test_ai_timeout_returns_504_and_saves_no_report(client_factory):
    def slow(request):
        raise httpx.ReadTimeout("too slow")

    client = client_factory(slow)
    response = analyze(client)
    assert response.status_code == 504
    assert response.json()["code"] == "AI_ENGINE_TIMEOUT"
    assert client.get("/api/cases/TG-TEST-0001/report").status_code == 404


def test_ai_unavailable_returns_503(client_factory):
    def down(request):
        raise httpx.ConnectError("refused")

    response = analyze(client_factory(down))
    assert response.status_code == 503 and response.json()["code"] == "AI_ENGINE_UNAVAILABLE"


@pytest.mark.parametrize("status", [500, 502, 429, 401, 403])
def test_ai_error_statuses_map_to_503(client_factory, status):
    assert analyze(client_factory(lambda r: httpx.Response(status))).status_code == 503


def test_ai_not_configured_returns_503(client_factory):
    response = analyze(client_factory(ai_engine_url=""))
    assert response.status_code == 503
    assert "not configured" in response.json()["message"]


def test_disabled_engine_never_produces_a_decision(client_factory):
    response = analyze(client_factory(ai_engine_mode="disabled"))
    assert response.status_code == 503 and "decision" not in response.json()


def test_malformed_json_from_ai_returns_502(client_factory):
    response = analyze(client_factory(lambda r: httpx.Response(200, content=b"<html>oops</html>")))
    assert response.status_code == 502
    assert response.json()["code"] == "AI_ENGINE_INVALID_RESPONSE"


def test_ai_response_missing_fields_returns_502(client_factory):
    body = {"decision": "APPROVE"}
    response = analyze(client_factory(lambda r: httpx.Response(200, json=body)))
    assert response.status_code == 502
    message = response.json()["message"]
    assert "reasonCode" in message and "explanation" in message


def test_unexpected_decision_value_returns_502(client_factory):
    bad = good_ai_result(decision="MAYBE")
    response = analyze(client_factory(lambda r: httpx.Response(200, json=bad)))
    assert response.status_code == 502 and "decision" in response.json()["message"]


def test_confidence_out_of_range_returns_502(client_factory):
    bad = good_ai_result(confidence=1.7)
    assert analyze(client_factory(lambda r: httpx.Response(200, json=bad))).status_code == 502


def test_unknown_stage_status_returns_502(client_factory):
    bad = good_ai_result()
    bad["stages"][0]["status"] = "probably-fine"
    assert analyze(client_factory(lambda r: httpx.Response(200, json=bad))).status_code == 502


def test_evidence_reference_to_missing_evidence_returns_502(client_factory):
    bad = good_ai_result()
    bad["stages"][0]["evidenceIds"] = ["EVID-999"]
    response = analyze(client_factory(lambda r: httpx.Response(200, json=bad)))
    assert response.status_code == 502 and "EVID-999" in response.json()["message"]


def test_evidence_reference_check_can_be_disabled(client_factory):
    bad = good_ai_result()
    bad["stages"][0]["evidenceIds"] = ["EVID-999"]
    client = client_factory(lambda r: httpx.Response(200, json=bad), ai_engine_strict_evidence_refs=False)
    assert analyze(client).status_code == 200


def test_stage_claiming_verification_without_documents_returns_502(client_factory):
    bad = good_ai_result()
    bad["stages"].append({"key": "exception", "status": "verified", "summary": "made up", "evidenceIds": []})
    response = analyze(client_factory(lambda r: httpx.Response(200, json=bad)))
    assert response.status_code == 502 and "exception" in response.json()["message"]


def test_stage_not_provided_although_documents_were_sent_returns_502(client_factory):
    bad = good_ai_result()
    bad["stages"][0]["status"] = "not_provided"
    assert analyze(client_factory(lambda r: httpx.Response(200, json=bad))).status_code == 502


def test_invalid_ai_response_leaves_case_pending_without_report(client_factory):
    client = client_factory(lambda r: httpx.Response(200, json={"decision": "APPROVE"}))
    analyze(client)
    assert client.get("/api/cases").json()["cases"][0]["status"] == "PENDING"
    assert client.get("/api/cases/TG-TEST-0001/report").status_code == 404


def test_response_wrapped_in_envelope_is_supported(client_factory):
    client = client_factory(lambda r: httpx.Response(200, json={"result": good_ai_result()}), ai_engine_response_path="result")
    assert analyze(client).status_code == 200


def test_string_inconsistencies_and_facts_are_accepted(client_factory):
    result = good_ai_result(inconsistencies=["Amount differs"], verifiedFacts=["Order exists"])
    body = analyze(client_factory(lambda r: httpx.Response(200, json=result))).json()
    assert body["inconsistencies"] == [{"description": "Amount differs"}]
    assert body["verifiedFacts"] == [{"statement": "Order exists"}]


def test_confidence_is_never_invented(client_factory):
    result = good_ai_result()
    del result["confidence"]
    body = analyze(client_factory(lambda r: httpx.Response(200, json=result))).json()
    assert "confidence" not in body


# ---- DEMO / MOCK adapter -----------------------------------------------------------

def test_mock_mode_is_refused_in_production():
    with pytest.raises(ValidationError):
        Settings(_env_file=None, app_env="production", ai_engine_mode="mock")


def test_mock_mode_is_clearly_labelled_and_verifies_nothing(client_factory):
    client = client_factory(ai_engine_mode="mock")
    response = analyze(client, files=upload_files(policy=[txt_file("policy.txt", "Refunds within 30 days.")]))
    assert response.status_code == 200
    body = response.json()
    assert body["reasonCode"] == "MOCK-DEMO"
    assert "MOCK" in body["explanation"]
    assert body["decision"] == "ESCALATE" and body["humanReview"]["recommended"] is True
    assert "confidence" not in body
    assert body["verifiedFacts"] == []
    assert all(s["status"] in {"unverified", "not_provided"} for s in body["stages"])
    with client.app.state.session_factory() as db:
        assert db.query(Report).one().engine_mode == "mock"
