import re
import sqlite3
import time
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from airgap.tools.base import ToolSpec

FORBIDDEN = re.compile(
    r"\b(attach|detach|pragma|load_extension|insert|update|delete|drop|alter|create|vacuum)\b", re.I
)


def validate_select(sql: str) -> str:
    s = sql.strip().rstrip(";").strip()
    if ";" in s:
        raise ValueError("multiple statements are not allowed")
    if not re.match(r"(?i)^(select|with)\b", s):
        raise ValueError("only SELECT queries are allowed")
    if FORBIDDEN.search(s):
        raise ValueError("forbidden keyword in query")
    return s


class SqlArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sql: str = Field(min_length=6, max_length=500)


def make_sql_query(db_path: Path, max_rows: int = 50, max_seconds: float = 5.0) -> ToolSpec:
    db_path = Path(db_path).resolve()

    def fn(args: SqlArgs) -> str:
        sql = validate_select(args.sql)
        # Defence in depth: validation above AND a read-only connection.
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
        deadline = time.monotonic() + max_seconds
        conn.set_progress_handler(lambda: 1 if time.monotonic() > deadline else 0, 10_000)  # abort runaway queries
        try:
            cur = conn.execute(sql)
            cols = [c[0] for c in cur.description or []]
            rows = cur.fetchmany(max_rows)
        finally:
            conn.close()
        lines = [" | ".join(cols)] + [" | ".join(str(v) for v in r) for r in rows]
        return "\n".join(lines)

    return ToolSpec(
        name="sql_query",
        description='Read-only SQL (SELECT only). Tables: inventory(part, qty, unit_cost), orders(order_id, part, qty, status). args: {"sql": "SELECT ..."}',
        args_model=SqlArgs,
        fn=fn,
    )
