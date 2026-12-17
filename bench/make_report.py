"""Usage: python bench/make_report.py  ->  bench/reports/RESULTS.md (built from bench/reports/*.json)"""
import json
from pathlib import Path

from airgap.reporting import render_results

REPORTS = Path(__file__).parent / "reports"


def main() -> None:
    reports = [json.loads(p.read_text()) for p in sorted(REPORTS.glob("*.json"))]
    if not reports:
        raise SystemExit("no reports found: run bench/run_bench.py first")
    meta = {k: v for k, v in reports[0].get("meta", {}).items() if k != "backend_config"}
    (REPORTS / "RESULTS.md").write_text(render_results(reports, meta))
    print(f"wrote {REPORTS / 'RESULTS.md'} from {len(reports)} report(s)")


if __name__ == "__main__":
    main()
