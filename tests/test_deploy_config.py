"""Static checks on the Compose stack. These do not prove isolation (only a capture on a real
host does), but they stop a later edit from silently weakening it."""
from pathlib import Path

import pytest
import yaml

COMPOSE = yaml.safe_load((Path(__file__).resolve().parents[1] / "deploy" / "compose" / "docker-compose.yml").read_text())
SERVICES = COMPOSE["services"]
NETWORKS = COMPOSE["networks"]


def test_internal_network_is_internal():
    assert NETWORKS["internal"]["internal"] is True


def test_only_edge_proxy_touches_the_non_internal_network():
    non_internal = {n for n, cfg in NETWORKS.items() if not (cfg or {}).get("internal")}
    for name, svc in SERVICES.items():
        attached = set(svc["networks"])
        if attached & non_internal:
            assert name == "edge", f"{name} must not be attached to {attached & non_internal}"


def test_only_edge_publishes_ports_and_only_on_localhost():
    for name, svc in SERVICES.items():
        for port in svc.get("ports", []):
            assert name == "edge" and str(port).startswith("127.0.0.1:"), (name, port)


@pytest.mark.parametrize("name", list(SERVICES))
def test_containers_are_hardened(name):
    svc = SERVICES[name]
    assert "no-new-privileges:true" in svc["security_opt"]
    assert svc["cap_drop"] == ["ALL"]


@pytest.mark.parametrize("name", ["gateway", "edge"])
def test_app_containers_have_read_only_root(name):
    assert SERVICES[name]["read_only"] is True


def test_gateway_has_persistent_audit_volume_and_container_paths():
    gw = SERVICES["gateway"]
    assert any(v.startswith("audit_data:") for v in gw["volumes"])
    assert gw["environment"]["AIRGAP_AUDIT_PATH"].startswith("/var/lib/airgap/")
    assert gw["environment"]["AIRGAP_BACKEND_URL"].startswith("http://llm:")


def test_prometheus_is_optional_and_internal_only():
    prom = SERVICES["prometheus"]
    assert prom["profiles"] == ["observability"] and prom["networks"] == ["internal"] and "ports" not in prom
