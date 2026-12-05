from sqlalchemy.exc import OperationalError

from app.database import get_db
from app.main import app


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_db_health_uses_test_database(client):
    r = client.get("/health/db")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["database"].endswith("_test")
    assert body["migration"] == "0001_initial"


def test_db_health_returns_503_when_db_unreachable(client):
    class Broken:
        def execute(self, *a, **k):
            raise OperationalError("SELECT 1", {}, Exception("bağlantı yok"))

    app.dependency_overrides[get_db] = lambda: Broken()
    r = client.get("/health/db")
    assert r.status_code == 503


def test_swagger_and_openapi(client):
    assert client.get("/docs").status_code == 200
    paths = client.get("/openapi.json").json()["paths"]
    assert {
        "/health", "/health/db", "/api/glasses", "/api/catalog", "/api/glasses/{slug}",
        "/api/glasses/{slug}/rating", "/api/glasses/{slug}/reviews", "/api/recommendation-rules",
    } <= set(paths)
