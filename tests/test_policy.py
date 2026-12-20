import pytest

from airgap.runtime.policy import PolicyError


def test_reader_cannot_use_sql(policy):
    with pytest.raises(PolicyError):
        policy.authorize("reader", "sql_query", {"sql": "SELECT 1"})


def test_analyst_can_use_sql(policy):
    spec, args = policy.authorize("analyst", "sql_query", {"sql": "SELECT qty FROM inventory"})
    assert spec.name == "sql_query"


def test_unknown_tool_and_role(policy):
    with pytest.raises(PolicyError):
        policy.authorize("analyst", "shell", {"cmd": "ls"})
    with pytest.raises(PolicyError):
        policy.authorize("root", "calculator", {"expression": "1+1"})


def test_extra_args_rejected(policy):
    with pytest.raises(PolicyError):
        policy.authorize("reader", "calculator", {"expression": "1+1", "evil": "x"})


def test_tool_list_depends_on_role(policy):
    assert "sql_query" not in policy.describe_tools("reader")
    assert "sql_query" in policy.describe_tools("analyst")
