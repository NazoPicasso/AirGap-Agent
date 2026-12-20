import json
import os
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest

from airgap.rag.bm25 import BM25, tokenize
from airgap.rag.chunking import chunk_text
from airgap.rag.embeddings import HashingEmbedder, OpenAICompatEmbedder
from airgap.rag.index import RagIndex
from airgap.rag.tool import RagArgs, make_rag_search

BENCH_DOCS = Path(__file__).resolve().parents[1] / "bench" / "fixtures" / "docs"


def test_bm25_nonnegative_on_tiny_corpora():
    scores = BM25([tokenize("pump flow rate")]).scores(tokenize("pump flow"))
    assert scores[0] > 0  # the classic IDF formula would give <= 0 here


def test_chunking_packs_and_windows():
    chunks = chunk_text("a.txt", "para one\n\npara two\n\n" + "x" * 2000, max_chars=300, overlap=50)
    assert chunks[0].chunk_id == "a.txt#0" and "para one" in chunks[0].text
    assert all(len(c.text) <= 300 + 2 for c in chunks)
    assert len(chunks) >= 7


def test_lexical_retrieval_on_bench_docs():
    idx = RagIndex.build_from_dir(BENCH_DOCS)
    top = idx.search("rated flow of the ZX-200 pump", k=3)
    assert top[0].chunk.source == "pump_spec.txt"
    assert idx.search("zzzz qqqq xxxx", k=3) == []


def test_hashing_embedder_is_deterministic_and_normalised():
    e = HashingEmbedder()
    a, b = e.embed(["rated flow pump"])[0], e.embed(["rated flow pump"])[0]
    assert a == b and abs(sum(x * x for x in a) - 1) < 1e-9


def test_hybrid_and_dense_modes_work():
    idx = RagIndex.build_from_dir(BENCH_DOCS, HashingEmbedder(), min_dense=0.1)
    hybrid = idx.search("rated flow ZX-200", k=3, mode="hybrid")
    assert hybrid[0].chunk.source == "pump_spec.txt" and hybrid[0].bm25_rank == 1
    dense = idx.search("rated flow ZX-200", k=3, mode="dense")
    assert dense and all(h.bm25_rank is None for h in dense)


def test_save_load_roundtrip_and_embedder_mismatch(tmp_path):
    idx = RagIndex.build_from_dir(BENCH_DOCS, HashingEmbedder())
    idx.save(tmp_path / "i.json")
    loaded = RagIndex.load(tmp_path / "i.json", HashingEmbedder())
    assert len(loaded.chunks) == len(idx.chunks)
    assert loaded.search("rated flow", k=1)[0].chunk.source == "pump_spec.txt"
    with pytest.raises(ValueError):
        RagIndex.load(tmp_path / "i.json", None)
    with pytest.raises(ValueError):
        RagIndex.load(tmp_path / "i.json", HashingEmbedder(dim=64))


def test_symlink_escape_is_not_indexed(tmp_path):
    docs = tmp_path / "docs"
    docs.mkdir()
    (docs / "ok.txt").write_text("normal content about pumps")
    outside = tmp_path / "secret.txt"
    outside.write_text("top secret launch codes")
    os.symlink(outside, docs / "link.txt")
    idx = RagIndex.build_from_dir(docs)
    assert idx.search("launch codes") == []


def test_rag_tool_output_has_citation_labels():
    tool = make_rag_search(RagIndex.build_from_dir(BENCH_DOCS))
    out = tool.fn(RagArgs(query="inspection interval ZX-200"))
    assert out.startswith("[maintenance_policy.txt#0]") or "[maintenance_policy.txt#0]" in out
    assert tool.fn(RagArgs(query="zzzz qqqq")) == "no matches"


class EmbedHandler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        data = [{"index": i, "embedding": [float(len(t)), 1.0, 0.0]} for i, t in enumerate(body["input"])]
        raw = json.dumps({"data": list(reversed(data))}).encode()  # out of order on purpose
        self.send_response(200)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)


def test_openai_compat_embedder_orders_and_normalises():
    srv = HTTPServer(("127.0.0.1", 0), EmbedHandler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    try:
        e = OpenAICompatEmbedder(f"http://127.0.0.1:{srv.server_port}/v1", "m", batch_size=2)
        vecs = e.embed(["a", "bbb", "cc"])
        assert len(vecs) == 3
        assert vecs[0][0] < vecs[1][0]  # "a" (len 1) before "bbb" (len 3): order restored
        assert all(abs(sum(x * x for x in v) - 1) < 1e-9 for v in vecs)
    finally:
        srv.shutdown()
