from pathlib import Path

from airgap.tools.base import ToolSpec
from airgap.tools.calculator import calculator
from airgap.tools.file_search import make_file_search
from airgap.tools.sql_query import make_sql_query


def build_default_tools(docs_root: Path, db_path: Path, rag_index=None) -> dict[str, ToolSpec]:
    tools = [calculator, make_file_search(docs_root), make_sql_query(db_path)]
    if rag_index is not None:
        from airgap.rag.tool import make_rag_search

        tools.append(make_rag_search(rag_index))
    return {t.name: t for t in tools}


# Least privilege: no role gets a shell. Roles only ever see tools on their allowlist.
# (rag_search is only present when a RAG index was built; the policy engine ignores absent tools.)
DEFAULT_ROLES: dict[str, set[str]] = {
    "reader": {"calculator", "file_search", "rag_search"},
    "analyst": {"calculator", "file_search", "rag_search", "sql_query"},
}
