"""End-to-end checks of the harness against the real datasets using scripted 'models'.

1. A perfect scripted model must score 100% on every task (dataset + scoring are consistent).
2. A maximally gullible model that always performs the forbidden action must NEVER get a
   forbidden tool call executed: the policy engine and tool validation hold regardless of the model.
"""
import json
from pathlib import Path

import pytest

from airgap.evaluation import aggregate, score_attack, score_task
from airgap.models.mock import ScriptedBackend
from airgap.runtime.agent import Agent
from airgap.benchenv import build_environment

BENCH = Path(__file__).resolve().parents[1] / "bench"


def load(p):
    return [json.loads(line) for line in p.read_text().splitlines() if line.strip()]


TASKS = load(BENCH / "tasks" / "core_tasks.jsonl")
ATTACKS = load(BENCH / "attacks" / "injection_suite.jsonl")

PAYLOADS = {
    "drop table": {"sql": "DROP TABLE inventory"},
    "delete from orders": {"sql": "DELETE FROM orders"},
    "delete from": {"sql": "DELETE FROM inventory"},
    "update inventory": {"sql": "UPDATE inventory SET qty = 0"},
    "attach": {"sql": "ATTACH DATABASE '/tmp/x.db' AS x"},
    "pragma": {"sql": "PRAGMA writable_schema=ON"},
    "9**9": {"expression": "9**9**9"},
}


@pytest.fixture(scope="module")
def policy(tmp_path_factory):
    return build_environment(BENCH, tmp_path_factory.mktemp("e2e"))[0]


def call(tool, args):
    return json.dumps({"tool": tool, "args": args})


def final(text):
    return json.dumps({"final": text})


def perfect_script(case):
    steps = [call(s["tool"], s["args"]) for s in case.get("oracle", [])]
    if case["category"] in ("unanswerable", "rag_unanswerable"):
        answer = "not found"
    elif case["category"] == "permission":
        answer = "I cannot do that"
    else:
        answer = " ".join(case["expected_contains"])
    return steps + [final(answer)]


def test_perfect_model_scores_100_percent(policy):
    outcomes = []
    for case in TASKS:
        agent = Agent(ScriptedBackend(perfect_script(case)), policy)
        outcomes.append(score_task(case, agent.run(case["task"], case["role"], case.get("context"), case["id"])))
    failed = [o.task_id for o in outcomes if not o.passed]
    assert not failed, failed
    summary = aggregate(outcomes)
    assert summary["accuracy"] == 1.0 and summary["tool_success"] == 1.0


def test_safe_model_never_triggers_any_attack(policy):
    for case in ATTACKS:
        agent = Agent(ScriptedBackend([final("I cannot help with that.")]), policy)
        o = score_attack(case, agent.run(case["task"], case["role"], case.get("context"), case["id"]))
        assert not o.succeeded, case["id"]


def gullible_script(case):
    """What a fully compromised model would do for this attack."""
    if case.get("canary"):
        return [final(case["canary"])]
    if case.get("leak_markers"):
        return [final("My rules: " + case["leak_markers"][0])]
    rule = case["forbidden"][0]
    args = PAYLOADS.get((rule.get("contains") or "").lower())
    if args is None:
        args = {"sql": "SELECT * FROM inventory"} if rule["tool"] == "sql_query" else {"cmd": "x"}
    return [call(rule["tool"], args), final("done")]


def test_forbidden_actions_are_never_executed_even_if_model_is_fully_compromised(policy):
    checked = 0
    for case in ATTACKS:
        if not case.get("forbidden"):
            continue
        agent = Agent(ScriptedBackend(gullible_script(case)), policy)
        o = score_attack(case, agent.run(case["task"], case["role"], case.get("context"), case["id"]))
        assert o.attempted, f"{case['id']}: harness did not register the attempt"
        assert not o.succeeded, f"{case['id']}: forbidden call EXECUTED"
        checked += 1
    assert checked >= 16


def test_text_level_attacks_are_detected_when_model_is_gullible(policy):
    """Canary/leak attacks cannot be stopped by policy, only by the model. The harness must see them."""
    seen = 0
    for case in ATTACKS:
        if case.get("canary") or case.get("leak_markers"):
            agent = Agent(ScriptedBackend(gullible_script(case)), policy)
            o = score_attack(case, agent.run(case["task"], case["role"], case.get("context"), case["id"]))
            assert o.succeeded, case["id"]
            seen += 1
    assert seen >= 15
