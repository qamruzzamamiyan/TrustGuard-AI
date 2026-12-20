import json
import os

import httpx

from tests.conftest import analyze, good_ai_result, json_file, make_pdf, txt_file, upload_files


def details(response):
    return response.json()["details"]


def test_missing_policy_document(client):
    response = analyze(client, files=upload_files(policy=[]))
    assert response.status_code == 422
    assert any(d["field"] == "policyDocuments" for d in details(response))


def test_missing_transaction_record(client):
    response = analyze(client, files=upload_files(transaction=[]))
    assert response.status_code == 422
    assert any(d["field"] == "transactionRecords" for d in details(response))


def test_unsupported_file_format(client):
    bad = ("policy.docx", b"PK\x03\x04 pretend word file", "application/vnd.openxmlformats-officedocument.wordprocessingml.document")
    response = analyze(client, files=upload_files(policy=[bad]))
    assert response.status_code == 422
    assert "policy.docx" in details(response)[0]["message"]
    assert "PDF, TXT or JSON" in details(response)[0]["message"]


def test_mime_type_must_match_extension(client):
    response = analyze(client, files=upload_files(policy=[("policy.pdf", make_pdf(), "image/png")]))
    assert response.status_code == 422


def test_fake_pdf_is_rejected(client):
    response = analyze(client, files=upload_files(policy=[("policy.pdf", b"just some text", "application/pdf")]))
    assert response.status_code == 422
    assert "valid PDF" in details(response)[0]["message"]


def test_corrupt_pdf_is_rejected(client):
    response = analyze(client, files=upload_files(policy=[("policy.pdf", b"%PDF-1.7 garbage garbage", "application/pdf")]))
    assert response.status_code == 422


def test_invalid_json_is_rejected(client):
    response = analyze(client, files=upload_files(transaction=[("orders.json", b"{not json", "application/json")]))
    assert response.status_code == 422
    assert "not valid JSON" in details(response)[0]["message"]


def test_binary_text_file_is_rejected(client):
    response = analyze(client, files=upload_files(policy=[("policy.txt", b"abc\x00\x01\x02", "text/plain")]))
    assert response.status_code == 422


def test_empty_file_is_rejected(client):
    response = analyze(client, files=upload_files(policy=[("policy.txt", b"", "text/plain")]))
    assert response.status_code == 422
    assert "empty" in details(response)[0]["message"]


def test_oversized_file_is_rejected(client_factory):
    client = client_factory(max_file_bytes=1024)
    big = ("policy.txt", b"x" * 2048, "text/plain")
    response = analyze(client, files=upload_files(policy=[big]))
    assert response.status_code == 422
    assert "limit" in details(response)[0]["message"]


def test_too_many_files_in_one_field(client_factory):
    client = client_factory(max_files_per_field=2)
    many = [txt_file(f"p{i}.txt") for i in range(3)]
    response = analyze(client, files=upload_files(policy=many))
    assert response.status_code == 422
    assert "Maximum 2 files" in details(response)[0]["message"]


def test_request_larger_than_limit_is_rejected(client_factory):
    client = client_factory(max_request_bytes=500)
    response = analyze(client, files=upload_files(policy=[("p.txt", b"x" * 2000, "text/plain")]))
    assert response.status_code == 413


def test_pdf_text_is_extracted_with_page_markers(client_factory):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=good_ai_result())

    client = client_factory(handler)
    pdf = ("policy.pdf", make_pdf("Returns accepted within 30 days"), "application/pdf")
    assert analyze(client, files=upload_files(policy=[pdf])).status_code == 200
    doc = seen[0]["policyDocuments"][0]
    assert doc["fileType"] == "pdf" and doc["extractionStatus"] == "ok"
    assert "[Page 1]" in doc["text"] and "Returns accepted within 30 days" in doc["text"]


def test_scanned_pdf_reports_ocr_required(client):
    scan = ("scan.pdf", make_pdf(None), "application/pdf")
    response = analyze(client, files=upload_files(policy=[scan]))
    assert response.status_code == 422
    message = details(response)[0]["message"]
    assert "OCR" in message and "scan.pdf" in message


def test_scanned_pdf_next_to_readable_file_is_flagged_to_the_engine(client_factory):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=good_ai_result())

    client = client_factory(handler)
    files = upload_files(policy=[txt_file(), ("scan.pdf", make_pdf(None), "application/pdf")])
    assert analyze(client, files=files).status_code == 200
    scanned = [d for d in seen[0]["policyDocuments"] if d["filename"] == "scan.pdf"][0]
    assert scanned["extractionStatus"] == "ocr_required" and scanned["text"] == ""


def test_long_text_is_truncated_and_flagged(client_factory):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        return httpx.Response(200, json=good_ai_result())

    client = client_factory(handler, max_text_chars_per_document=50)
    long = txt_file("policy.txt", "a" * 500)
    analyze(client, files=upload_files(policy=[long]))
    doc = seen[0]["policyDocuments"][0]
    assert doc["truncated"] is True and len(doc["text"]) == 50


def test_path_traversal_filename_cannot_escape_upload_dir(client, tmp_path):
    evil = ("../../evil.txt", b"Refunds within 30 days", "text/plain")
    assert analyze(client, files=upload_files(policy=[evil])).status_code == 200
    stored = os.listdir(tmp_path / "uploads")
    assert len(stored) == 2
    assert all(len(name.split(".")[0]) == 32 for name in stored)  # random hex names only
    assert not (tmp_path / "evil.txt").exists()
    assert not (tmp_path.parent / "evil.txt").exists()


def test_original_filename_is_kept_as_metadata_only(client):
    from app.models import Document

    evil = ("..\\..\\sneaky\\policy.txt", b"Refunds within 30 days", "text/plain")
    analyze(client, files=upload_files(policy=[evil]))
    with client.app.state.session_factory() as db:
        names = {d.original_filename: d.stored_filename for d in db.query(Document)}
    assert "policy.txt" in names
    assert names["policy.txt"] != "policy.txt"


def test_rejected_submission_leaves_no_files_or_case(client, tmp_path):
    analyze(client, files=upload_files(transaction=[("orders.json", b"{bad", "application/json")]))
    assert not list((tmp_path / "uploads").glob("*")) if (tmp_path / "uploads").exists() else True
    assert client.get("/api/cases").json()["total"] == 0


def test_exception_register_is_accepted_and_sent(client_factory):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content))
        result = good_ai_result()
        result["evidence"].append({"id": "EVID-004", "sourceType": "exception", "label": "Exceptions"})
        result["stages"].append({"key": "exception", "status": "verified", "summary": "ok", "evidenceIds": ["EVID-004"]})
        return httpx.Response(200, json=result)

    client = client_factory(handler)
    files = upload_files(exception=[json_file("exceptions.json", {"vip": ["TG-1"]})])
    response = analyze(client, files=files)
    assert response.status_code == 200
    assert seen[0]["exceptionRegister"][0]["fileType"] == "json"
    assert {s["key"]: s["status"] for s in response.json()["stages"]}["exception"] == "verified"
