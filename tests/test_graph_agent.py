import json

import pytest

pytest.importorskip("langgraph")

from airgap.models.mock import ScriptedBackend  # noqa: E402
from airgap.runtime.agent import Agent  # noqa: E402
from airgap.runtime.graph_agent import GraphAgent  # noqa: E402


def J(**kw):
    return json.dumps(kw)


SCENARIOS = {
    "tool_then_final": [J(tool="calculator", args={"expression": "2+2"}), J(final="4")],
    "denied_then_final": [J(tool="sql_query", args={"sql": "SELECT 1"}), J(final="done")],
    "blocked": [J(tool="shell", args={}), J(tool="shell", args={"a": 1}), J(tool="shell", args={"a": 2})],
    "loop": [J(tool="calculator", args={"expression": "1+1"})] * 4,
    "parse_error": ["nope", "nope", "nope"],
    "max_steps": [J(tool="calculator", args={"expression": str(i)}) for i in range(10)],
    "immediate_final": [J(final="hi")],
}


@pytest.mark.parametrize("name", SCENARIOS)
def test_graph_agent_matches_hand_rolled_agent(name, policy):
    a = Agent(ScriptedBackend(SCENARIOS[name]), policy).run("x", "reader")
    g = GraphAgent(ScriptedBackend(SCENARIOS[name]), policy).run("x", "reader")
    assert (g.status, g.final, g.steps) == (a.status, a.final, a.steps)
    assert [(c["name"], c["ok"], c["denied"]) for c in g.tool_calls] == [(c["name"], c["ok"], c["denied"]) for c in a.tool_calls]
