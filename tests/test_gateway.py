import json

from fastapi.testclient import TestClient

from airgap.audit.log import AuditLog
from airgap.gateway.app import create_app
from airgap.gateway.main import parse_keys
from airgap.models.mock import ScriptedBackend
from airgap.runtime.agent import Agent

import pytest


def client(policy, tmp_path, responses=None, limit=30):
    agent = Agent(ScriptedBackend(responses or [json.dumps({"final": "ok"})] * 10), policy,
                  AuditLog(tmp_path / "a.jsonl"))
    return TestClient(create_app(agent, {"k-reader": "reader"}, rate_limit_per_min=limit))


def test_requires_key(policy, tmp_path):
    c = client(policy, tmp_path)
    assert c.post("/v1/run", json={"task": "hi"}).status_code == 401
    assert c.post("/v1/run", json={"task": "hi"}, headers={"X-API-Key": "wrong"}).status_code == 401


def test_run_ok(policy, tmp_path):
    c = client(policy, tmp_path)
    r = c.post("/v1/run", json={"task": "hi"}, headers={"X-API-Key": "k-reader"})
    assert r.status_code == 200 and r.json()["final"] == "ok"
    assert c.get("/v1/audit/verify", headers={"X-API-Key": "k-reader"}).json() == {"intact": True}


def test_rate_limit(policy, tmp_path):
    c = client(policy, tmp_path, limit=2)
    h = {"X-API-Key": "k-reader"}
    assert c.post("/v1/run", json={"task": "a"}, headers=h).status_code == 200
    assert c.post("/v1/run", json={"task": "a"}, headers=h).status_code == 200
    assert c.post("/v1/run", json={"task": "a"}, headers=h).status_code == 429


def test_fail_closed_without_keys(policy, tmp_path):
    agent = Agent(ScriptedBackend([]), policy)
    with pytest.raises(RuntimeError):
        create_app(agent, {})


def test_parse_keys_validates_roles():
    assert parse_keys("a:reader,b:analyst") == {"a": "reader", "b": "analyst"}
    with pytest.raises(ValueError):
        parse_keys("a:superuser")
    assert parse_keys("") == {}
