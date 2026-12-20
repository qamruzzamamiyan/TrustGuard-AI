import httpx
from sqlalchemy.exc import OperationalError

from app.database import get_db
from tests.conftest import good_ai_result  # noqa: F401


def test_health_ok_when_engine_responds(client):
    response = client.get("/api/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["backend"]["status"] == "ok"
    assert body["database"]["status"] == "ok"  # database connection works
    assert body["aiEngine"]["status"] == "ok"
    assert body["aiEngine"]["mode"] == "external"


def test_health_reports_unavailable_engine_as_unhealthy(client_factory):
    def down(request):
        raise httpx.ConnectError("refused")

    response = client_factory(down).get("/api/health")
    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "degraded"
    assert body["aiEngine"]["status"] == "unavailable"
    assert "AI engine" in body["message"]  # the frontend shows this text


def test_health_engine_http_error_is_unhealthy(client_factory):
    response = client_factory(lambda r: httpx.Response(500)).get("/api/health")
    assert response.status_code == 503


def test_health_unconfigured_engine_is_not_healthy(client_factory):
    response = client_factory(ai_engine_url="").get("/api/health")
    assert response.status_code == 503
    assert response.json()["aiEngine"]["status"] == "not_configured"


def test_health_disabled_engine_is_not_healthy(client_factory):
    response = client_factory(ai_engine_mode="disabled").get("/api/health")
    assert response.status_code == 503
    assert response.json()["aiEngine"]["status"] == "disabled"


def test_health_mock_mode_is_labelled(client_factory):
    response = client_factory(ai_engine_mode="mock").get("/api/health")
    assert response.status_code == 200
    ai = response.json()["aiEngine"]
    assert ai["status"] == "mock"
    assert "MOCK" in ai["message"]


def test_health_reports_database_failure(client):
    class BrokenSession:
        def execute(self, *args, **kwargs):
            raise OperationalError("SELECT 1", {}, Exception("db down"))

        def close(self):
            pass

    client.app.dependency_overrides[get_db] = lambda: BrokenSession()
    response = client.get("/api/health")
    assert response.status_code == 503
    assert response.json()["database"]["status"] == "error"


def test_health_sends_credentials_to_engine(client_factory):
    seen = []

    def handler(request):
        seen.append(request)
        return httpx.Response(200)

    client_factory(handler).get("/api/health")
    assert seen[0].url.path == "/health"
    assert seen[0].headers["authorization"] == "Bearer test-key"
