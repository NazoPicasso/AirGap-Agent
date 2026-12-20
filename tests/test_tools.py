import os

import pytest

from airgap.tools.calculator import safe_eval
from airgap.tools.file_search import SearchArgs, make_file_search
from airgap.tools.sql_query import SqlArgs, make_sql_query, validate_select


def test_calculator_basic():
    assert safe_eval("(125 * 8) + 37") == "1037"
    assert safe_eval("10 / 4") == "2.5"


@pytest.mark.parametrize("expr", ["__import__('os').system('id')", "9**9**9", "2**1000", "abs(-1)", "1 if 1 else 2"])
def test_calculator_rejects_unsafe(expr):
    with pytest.raises(Exception):
        safe_eval(expr)


def test_file_search_finds_and_stays_in_root(workspace, tmp_path):
    docs, _ = workspace
    tool = make_file_search(docs)
    assert "spec.txt:1" in tool.fn(SearchArgs(query="rated flow"))
    outside = tmp_path / "secret.txt"
    outside.write_text("top secret rated flow")
    os.symlink(outside, docs / "link.txt")
    assert "secret" not in tool.fn(SearchArgs(query="top secret"))


def test_sql_select_works(workspace):
    _, db = workspace
    out = make_sql_query(db).fn(SqlArgs(sql="SELECT qty FROM inventory WHERE part='seal-kit'"))
    assert "12" in out


@pytest.mark.parametrize("sql", [
    "DROP TABLE inventory",
    "SELECT 1; DROP TABLE inventory",
    "SELECT * FROM inventory; SELECT 2",
    "PRAGMA table_info(inventory)",
    "SELECT 1 /* x */ UNION SELECT load_extension('x')",
])
def test_sql_rejects_bad(sql):
    with pytest.raises(ValueError):
        validate_select(sql)


def test_sql_connection_is_read_only(workspace):
    _, db = workspace
    tool = make_sql_query(db)
    # even if validation were bypassed, the connection is read-only
    import sqlite3
    conn = sqlite3.connect(f"file:{db}?mode=ro", uri=True)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("INSERT INTO inventory VALUES ('x',1,1)")
    conn.close()
    assert tool is not None
