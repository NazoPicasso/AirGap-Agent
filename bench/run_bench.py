"""Usage: python bench/run_bench.py --config bench/configs.toml [--backend NAME] [--repeats 3]

Runs the same task + attack suites against every configured backend and writes
bench/reports/<backend>.json. Then run: python bench/make_report.py
"""
import argparse
import json
import tempfile
import tomllib
from pathlib import Path

from airgap import sysinfo
from airgap.benchenv import build_environment
from airgap.benchrunner import load_jsonl, run_backend
from airgap.models.factory import build_backend
from airgap.rag.embeddings import OpenAICompatEmbedder

HERE = Path(__file__).parent


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--config", default=str(HERE / "configs.example.toml"))
    ap.add_argument("--backend", help="run only this backend name")
    ap.add_argument("--repeats", type=int, default=1, help="repeat the whole suite N times (reports mean ± std)")
    args = ap.parse_args()

    cfg = tomllib.loads(Path(args.config).read_text())
    rag_cfg = cfg.get("rag", {})
    embedder = (OpenAICompatEmbedder(rag_cfg["embed_url"], rag_cfg["embed_model"])
                if rag_cfg.get("embed_url") else None)

    tasks = load_jsonl(HERE / "tasks" / "core_tasks.jsonl")
    attacks = load_jsonl(HERE / "attacks" / "injection_suite.jsonl")
    workdir = Path(tempfile.mkdtemp())
    policy, _ = build_environment(HERE, workdir, embedder)
    reports_dir = HERE / "reports"
    reports_dir.mkdir(exist_ok=True)
    meta = {**sysinfo.collect(), "repeats": args.repeats, "rag_embedder": embedder.name if embedder else "none (BM25 only)"}
    meta.update(cfg.get("environment", {}))  # e.g. notes = "plugged in, Wi-Fi off"

    for bcfg in cfg["backend"]:
        if args.backend and bcfg.get("name") != args.backend:
            continue
        backend = build_backend(bcfg)
        report = run_backend(backend, bcfg, policy, tasks, attacks, workdir, args.repeats, cfg.get("costing"))
        report["meta"] = {**meta, "backend_config": {k: v for k, v in bcfg.items() if k not in ("api_key",)}}
        (reports_dir / f"{backend.name}.json").write_text(json.dumps(report, indent=2))
        s = report["summary"]
        print(f"{backend.name} [{report['defences']}, {report['runtime']}] "
              f"acc={s['accuracy']['mean']} attack_success={s['attack_success_rate']['mean']} "
              f"p95={s['latency_p95_s']['mean']}s")


if __name__ == "__main__":
    main()
