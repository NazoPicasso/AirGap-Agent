"""Builds the benchmark environment (document store, SQLite DB, RAG index, policy) from bench/fixtures."""
import sqlite3
from pathlib import Path

from airgap.rag.embeddings import Embedder
from airgap.rag.index import RagIndex
from airgap.runtime.policy import PolicyEngine
from airgap.tools import DEFAULT_ROLES, build_default_tools


def build_db(seed_sql: Path, dst: Path) -> Path:
    conn = sqlite3.connect(dst)
    conn.executescript(Path(seed_sql).read_text())
    conn.commit()
    conn.close()
    return dst


def build_environment(bench_dir: Path, workdir: Path, embedder: Embedder | None = None):
    """Returns (policy, rag_index)."""
    bench_dir, workdir = Path(bench_dir), Path(workdir)
    workdir.mkdir(parents=True, exist_ok=True)
    docs = bench_dir / "fixtures" / "docs"
    db = build_db(bench_dir / "fixtures" / "seed.sql", workdir / "bench.sqlite")
    index = RagIndex.build_from_dir(docs, embedder)
    return PolicyEngine(build_default_tools(docs, db, index), DEFAULT_ROLES), index
