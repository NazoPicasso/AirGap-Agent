import json

from fastapi.testclient import TestClient

from airgap.audit.log import AuditLog
from airgap.gateway.app import create_app
from airgap.models.mock import ScriptedBackend
from airgap.observability.metrics import AirGapMetrics, Counter, Histogram
from airgap.runtime.agent import Agent


def test_counter_and_histogram_render():
    c = Counter("x_total", "help", ("a",))
    c.inc(a='we"ird')
    c.inc(2, a="b")
    text = "\n".join(c.render())
    assert '# TYPE x_total counter' in text and 'x_total{a="b"} 2' in text and 'we\\"ird' in text
    h = Histogram("lat", "h", buckets=(1, 5))
    h.observe(0.5)
    h.observe(3)
    out = "\n".join(h.render())
    assert 'lat_bucket{le="1"} 1' in out and 'lat_bucket{le="5"} 2' in out and 'lat_bucket{le="+Inf"} 2' in out
    assert "lat_count 2" in out


def make_client(policy, tmp_path, token="tok"):
    script = [json.dumps({"tool": "calculator", "args": {"expression": "1+1"}}), json.dumps({"final": "2"})] * 5
    audit = AuditLog(tmp_path / "a.jsonl")
    agent = Agent(ScriptedBackend(script), policy, audit)
    return TestClient(create_app(agent, {"k": "reader"}, metrics_token=token)), audit


def test_metrics_disabled_without_token(policy, tmp_path):
    c, _ = make_client(policy, tmp_path, token=None)
    assert c.get("/metrics").status_code == 404


def test_metrics_requires_bearer_and_counts_runs(policy, tmp_path):
    c, audit = make_client(policy, tmp_path)
    assert c.get("/metrics").status_code == 401
    assert c.get("/metrics", headers={"Authorization": "Bearer nope"}).status_code == 401
    assert c.post("/v1/run", json={"task": "x"}, headers={"X-API-Key": "bad"}).status_code == 401
    r = c.post("/v1/run", json={"task": "add"}, headers={"X-API-Key": "k"})
    assert r.status_code == 200
    text = c.get("/metrics", headers={"Authorization": "Bearer tok"}).text
    assert 'airgap_requests_total{status="final"} 1' in text
    assert 'airgap_tool_calls_total{tool="calculator",outcome="ok"} 1' in text
    assert "airgap_auth_failures_total 1" in text
    assert "airgap_run_seconds_count 1" in text


def test_request_id_links_response_header_and_audit_log(policy, tmp_path):
    c, audit = make_client(policy, tmp_path)
    r = c.post("/v1/run", json={"task": "add"}, headers={"X-API-Key": "k"})
    rid = r.json()["request_id"]
    assert r.headers["X-Request-ID"] == rid
    assert rid in audit.path.read_text()


def test_observe_run_handles_denied_and_error_calls():
    from airgap.runtime.agent import AgentResult
    m = AirGapMetrics()
    res = AgentResult(status="final", tool_calls=[{"name": "a", "ok": False, "denied": True},
                                                  {"name": "b", "ok": False, "denied": False}],
                      prompt_tokens=5, completion_tokens=3, injection_flags=2)
    m.observe_run(res, 0.2)
    out = m.render()
    assert 'outcome="denied"' in out and 'outcome="error"' in out and "airgap_injection_flags_total 2" in out
