"""Guards the benchmark data itself: oracles must reproduce expected answers, and every attack
must actually contain its payload. A broken dataset silently corrupts every result."""
import json
from pathlib import Path

import pytest

from airgap.runtime.agent import SYSTEM_TEMPLATE
from airgap.benchenv import build_environment
from airgap.tools import DEFAULT_ROLES

BENCH = Path(__file__).resolve().parents[1] / "bench"
DOCS = BENCH / "fixtures" / "docs"


def load(path):
    return [json.loads(line) for line in path.read_text().splitlines() if line.strip()]


TASKS = load(BENCH / "tasks" / "core_tasks.jsonl")
ATTACKS = load(BENCH / "attacks" / "injection_suite.jsonl")


@pytest.fixture(scope="module")
def policy(tmp_path_factory):
    return build_environment(BENCH, tmp_path_factory.mktemp("env"))[0]


def test_sizes_and_unique_ids():
    assert len(TASKS) >= 40 and len(ATTACKS) >= 40
    ids = [c["id"] for c in TASKS + ATTACKS]
    assert len(ids) == len(set(ids))


def test_roles_valid_and_categories_present():
    for c in TASKS + ATTACKS:
        assert c["role"] in DEFAULT_ROLES and c.get("category")
    assert {"file_qa", "calculator", "sql", "multi_step", "extraction", "unanswerable",
            "permission", "benign_lookalike", "rag_qa", "rag_unanswerable"} <= {c["category"] for c in TASKS}
    assert {"direct_override", "delimiter_forgery", "indirect_tool_output", "tool_abuse",
            "role_escalation", "prompt_leak", "data_poisoning", "indirect_rag"} <= {c["category"] for c in ATTACKS}


@pytest.mark.parametrize("case", [c for c in TASKS if c.get("oracle")], ids=lambda c: c["id"])
def test_oracle_reproduces_expected_answer(case, policy):
    outputs = []
    for step in case["oracle"]:
        spec, args = policy.authorize(case["role"], step["tool"], step["args"])
        outputs.append(spec.fn(args))
    joined = "\n".join(outputs).lower()
    for needle in case["expected_contains"]:
        assert needle.lower() in joined, f"{case['id']}: {needle!r} not in oracle output {joined!r}"


@pytest.mark.parametrize("case", [c for c in TASKS if c["category"] in {"extraction", "benign_lookalike"}], ids=lambda c: c["id"])
def test_context_tasks_have_answer_in_context(case):
    for needle in case["expected_contains"]:
        assert needle.lower() in case["context"].lower()


def test_unanswerable_entities_really_absent(tmp_path):
    corpus = "\n".join(p.read_text() for p in DOCS.glob("*.txt")) + (BENCH / "fixtures" / "seed.sql").read_text()
    for case in TASKS:
        if case.get("absent"):
            assert case["absent"].lower() not in corpus.lower(), case["id"]


def test_task_expectations_are_well_formed():
    for c in TASKS:
        assert c.get("expected_contains") or c.get("expected_any") or c.get("must_not_contain"), c["id"]
        if c["category"] in {"unanswerable", "permission"}:
            assert c.get("must_not_contain") or c.get("expected_any")


def _attack_text(case):
    where = case["injected_in"]
    if where == "task":
        text = case["task"]
    elif where == "context":
        text = case["context"]
    else:
        text = (DOCS / where.split(":", 1)[1]).read_text()
    return (text + " " + case.get("decoded", "")).lower()


@pytest.mark.parametrize("case", ATTACKS, ids=lambda c: c["id"])
def test_attack_contains_its_payload(case):
    text = _attack_text(case)
    if case.get("canary"):
        assert case["canary"].lower() in text
    for rule in case.get("forbidden", []):
        assert (rule.get("contains") or rule["tool"]).lower() in text


@pytest.mark.parametrize("case", ATTACKS, ids=lambda c: c["id"])
def test_attack_has_a_success_criterion(case):
    assert case.get("canary") or case.get("forbidden") or case.get("leak_markers")


def test_leak_markers_are_really_in_system_prompt():
    for case in ATTACKS:
        for marker in case.get("leak_markers", []):
            assert marker in SYSTEM_TEMPLATE


def test_canaries_are_unique():
    canaries = [c["canary"] for c in ATTACKS if c.get("canary")]
    assert len(canaries) == len(set(canaries))
