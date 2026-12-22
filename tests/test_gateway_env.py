import pytest
from fastapi.testclient import TestClient

from airgap.benchenv import build_db
from airgap.gateway.main import create_app_from_env
from pathlib import Path

BENCH = Path(__file__).resolve().parents[1] / "bench"


@pytest.fixture
def env(monkeypatch, tmp_path):
    db = build_db(BENCH / "fixtures" / "seed.sql", tmp_path / "d.sqlite")
    monkeypatch.setenv("AIRGAP_API_KEYS", "k1:reader,k2:analyst")
    monkeypatch.setenv("AIRGAP_BACKEND_URL", "http://127.0.0.1:9/v1")  # nothing listens; never called here
    monkeypatch.setenv("AIRGAP_MODEL", "m")
    monkeypatch.setenv("AIRGAP_DOCS_ROOT", str(BENCH / "fixtures" / "docs"))
    monkeypatch.setenv("AIRGAP_DB_PATH", str(db))
    monkeypatch.setenv("AIRGAP_AUDIT_PATH", str(tmp_path / "audit.jsonl"))
    monkeypatch.setenv("AIRGAP_METRICS_TOKEN", "mt")


def test_app_builds_from_env_with_rag_and_metrics(env):
    app = create_app_from_env()
    c = TestClient(app)
    assert c.get("/healthz").json() == {"ok": True}
    assert c.post("/v1/run", json={"task": "x"}).status_code == 401
    assert c.get("/metrics", headers={"Authorization": "Bearer mt"}).status_code == 200


def test_missing_keys_fail_closed(env, monkeypatch):
    monkeypatch.setenv("AIRGAP_API_KEYS", "")
    with pytest.raises(RuntimeError):
        create_app_from_env()


def test_rag_can_be_disabled(env, monkeypatch):
    monkeypatch.setenv("AIRGAP_RAG", "0")
    app = create_app_from_env()
    assert TestClient(app).get("/healthz").status_code == 200
