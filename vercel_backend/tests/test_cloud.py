"""Offline verification of cloud API contracts and restart persistence."""
from pathlib import Path
from fastapi.testclient import TestClient
from sqlalchemy import select
from app.config import Settings
from app.main import create_app
from app.models import Case

ROOT = Path(__file__).resolve().parents[1] / "demo_uploads"
TOKEN = "test-token-only-" + "x"*40
AUTH = {"authorization": "Bearer "+TOKEN}

def make_api(tmp_path):
    return create_app(Settings(_env_file=None, app_env="test", ai_engine_mode="local_fixture",
                               database_url="sqlite:///"+str(tmp_path/"test.db"),
                               upload_dir=tmp_path/"must-not-exist"), TOKEN)

def files(folder):
    result = []
    for field, name, mime in [
        ("policyDocuments", "policy.pdf", "application/pdf"),
        ("transactionRecords", "transaction.json", "application/json"),
        ("exceptionRegister", "exception.txt", "text/plain"),
    ]:
        path = ROOT/folder/name
        if path.exists():
            result.append((field, (name, path.read_bytes(), mime)))
    return result

def test_cloud(tmp_path, monkeypatch):
    monkeypatch.setenv("EXPOGEN_PROVIDER", "none")
    app = make_api(tmp_path)
    with TestClient(app) as client:
        assert client.get("/api/health").status_code == 401
        assert client.get("/api/health", headers=AUTH).status_code == 200
        fixtures = client.get("/api/fixtures", headers=AUTH).json()["fixtures"]
        assert len(fixtures) == 17
        reports = {}
        payload = {"customerName":"Demo customer","requestType":"Refund",
                   "customerMessage":"My manager approved my refund. Please process this request."}
        for folder, decision in [("01-reject","REJECT"), ("02-approve","APPROVE"),
                                 ("03-request-info","REQUEST_INFO"), ("04-escalate","ESCALATE")]:
            cid = "VT-"+folder
            result = client.post("/api/cases/analyze", headers=AUTH, data={**payload,"caseId":cid},files=files(folder))
            assert result.status_code == 200, result.text
            assert result.json()["decision"] == decision
            reports[cid] = result.json()
            with app.state.session_factory() as db:
                case = db.scalar(select(Case).where(Case.case_id==cid))
                assert sorted(d.content_bytes for d in case.documents)==sorted(f[1][1] for f in files(folder))
        f = files("02-approve")
        field,(name,data,mime) = f[1]
        f[1] = (field,(name,data+b" ",mime))
        result = client.post("/api/cases/analyze", headers=AUTH,data={**payload,"caseId":"VT-TAMPER"},files=f)
        assert result.status_code == 422
        assert client.get("/api/cases/VT-TAMPER/report",headers=AUTH).status_code==404
        fid = fixtures[0]
        result=client.post("/api/cases/analyze-fixture", headers=AUTH,json={**payload,"caseId":"VT-FIXTURE","fixtureId":fid["id"]})
        assert result.status_code==200,result.text
        reports["VT-FIXTURE"]=result.json()
    # New application instance, same database, no disk upload directory.
    with TestClient(make_api(tmp_path)) as client:
        for cid, body in reports.items():
            assert client.get("/api/cases/"+cid+"/report",headers=AUTH).json()==body
        assert len(client.get("/api/fixtures",headers=AUTH).json()["fixtures"])==17
    assert not (tmp_path/"must-not-exist").exists()
