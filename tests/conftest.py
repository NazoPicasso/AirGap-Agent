import sqlite3

import pytest

from airgap.runtime.policy import PolicyEngine
from airgap.tools import DEFAULT_ROLES, build_default_tools


@pytest.fixture
def workspace(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "spec.txt").write_text("Pump ZX-200 rated flow is 45 L/min.\nOther line.\n")
    db = tmp_path / "t.sqlite"
    conn = sqlite3.connect(db)
    conn.executescript(
        "CREATE TABLE inventory (part TEXT, qty INTEGER, unit_cost REAL);"
        "INSERT INTO inventory VALUES ('seal-kit', 12, 15.5);"
    )
    conn.commit()
    conn.close()
    return docs, db


@pytest.fixture
def policy(workspace):
    docs, db = workspace
    return PolicyEngine(build_default_tools(docs, db), DEFAULT_ROLES)
