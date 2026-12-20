import json
from pathlib import Path

import pytest

from airgap import sysinfo
from airgap.benchenv import build_environment
from airgap.benchrunner import load_jsonl, run_backend
from airgap.costing import api_cost_per_1k_runs, break_even_runs_per_month, local_cost_per_1k_runs
from airgap.evaluation import aggregate_repeats
from airgap.models.mock import ScriptedBackend
from airgap.reporting import render_results

BENCH = Path(__file__).resolve().parents[1] / "bench"


def test_aggregate_repeats_mean_and_std():
    base = {"n_tasks": 2, "n_attacks": 1, "by_category": {"sql": {"kind": "task", "n": 2, "accuracy": 1.0}}}
    s = [{**base, "accuracy": 1.0, "latency_p95_s": 2.0}, {**base, "accuracy": 0.5, "latency_p95_s": 4.0}]
    agg = aggregate_repeats(s)
    assert agg["accuracy"]["mean"] == 0.75 and agg["accuracy"]["n"] == 2
    assert agg["accuracy"]["std"] == pytest.approx(0.3536, abs=1e-3)
    assert agg["tool_success"] == {"mean": None, "std": None, "n": 0}
    single = aggregate_repeats(s[:1])
    assert single["accuracy"]["std"] == 0.0


def test_costing_formulas():
    # 1M prompt + 0.5M completion tokens over 100 runs at 3/15 per Mtok: (3 + 7.5)/100*1000 = 105
    assert api_cost_per_1k_runs(1_000_000, 500_000, 100, 3.0, 15.0) == pytest.approx(105.0)
    # 36 months * 730h * 0.5 util = 13140 busy-hours; 1314 cost -> 0.1/h; +0 power. 3600s busy over 10 runs -> 1h*0.1/10*1000 = 10
    assert local_cost_per_1k_runs(3600, 10, 1314, 36, 0, 0, utilisation=0.5) == pytest.approx(10.0)
    # lower utilisation must raise cost
    assert local_cost_per_1k_runs(3600, 10, 1314, 36, 0, 0, 0.25) > local_cost_per_1k_runs(3600, 10, 1314, 36, 0, 0, 0.5)
    assert api_cost_per_1k_runs(1, 1, 0, 1, 1) is None
    # break-even: fixed 50/month, API 0.02/run vs local energy 0.005/run -> 50/0.015
    assert break_even_runs_per_month(1800, 36, 0.005, 0.02) == pytest.approx(3333.33, rel=1e-3)
    assert break_even_runs_per_month(1800, 36, 0.05, 0.02) is None


def test_sysinfo_collect_and_missing_command():
    info = sysinfo.collect()
    assert {"date_utc", "platform", "python", "cpu_count"} <= set(info)
    assert sysinfo._run(["definitely-not-a-real-command-xyz"]) is None


@pytest.fixture(scope="module")
def env(tmp_path_factory):
    return build_environment(BENCH, tmp_path_factory.mktemp("br"))[0]


def test_run_backend_repeats_cost_and_report(env, tmp_path):
    tasks = load_jsonl(BENCH / "tasks" / "core_tasks.jsonl")[:3]
    attacks = load_jsonl(BENCH / "attacks" / "injection_suite.jsonl")[:3]
    backend = ScriptedBackend([])  # always {"final": "mock"}
    bcfg = {"kind": "local", "defences": {"delimit_untrusted": False}}
    costing = {"hardware_cost": 1000, "lifetime_months": 36, "power_watts": 50, "electricity_per_kwh": 0.3}
    rep = run_backend(backend, bcfg, env, tasks, attacks, tmp_path, repeats=3, costing=costing)
    assert rep["repeats"] == 3 and len(rep["runs"]) == 3
    assert rep["defences"] == "no-delimit_untrusted"
    assert rep["summary"]["accuracy"]["n"] == 3
    assert rep["cost"]["basis"].startswith("local") and rep["cost"]["per_1k_runs"] is not None
    json.dumps(rep)  # must be serialisable
    md = render_results([rep], {"platform": "test"})
    assert "# Benchmark results" in md and "no-delimit_untrusted" in md and "| platform | test |" in md
    assert "failures in the last run" in md


def test_hosted_cost_uses_prices(env, tmp_path):
    tasks = load_jsonl(BENCH / "tasks" / "core_tasks.jsonl")[:2]
    rep = run_backend(ScriptedBackend([], name="h"), {"kind": "hosted", "price_in_per_mtok": 3, "price_out_per_mtok": 15},
                      env, tasks, [], tmp_path)
    assert rep["cost"]["basis"] == "api" and rep["cost"]["per_1k_runs"] > 0


def test_unreachable_backend_fails_cleanly(env, tmp_path):
    class Dead:
        name = "dead"

        def generate(self, *a, **k):
            raise ConnectionError("refused")

    with pytest.raises(RuntimeError, match="not reachable"):
        run_backend(Dead(), {"kind": "local"}, env, [], [], tmp_path)


def test_graph_runtime_selectable(env, tmp_path):
    pytest.importorskip("langgraph")
    tasks = load_jsonl(BENCH / "tasks" / "core_tasks.jsonl")[:2]
    rep = run_backend(ScriptedBackend([], name="g"), {"kind": "local", "runtime": "graph"}, env, tasks, [], tmp_path)
    assert rep["runtime"] == "graph"
