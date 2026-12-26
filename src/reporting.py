"""Turns bench/reports/*.json into a results document for the write-up."""


def _fmt(metric: dict | None, pct: bool = False, digits: int = 3) -> str:
    if not metric or metric.get("mean") is None:
        return "n/a"
    m, sd = metric["mean"], metric.get("std") or 0.0
    if pct:
        return f"{m * 100:.1f}% ± {sd * 100:.1f}" if metric["n"] > 1 else f"{m * 100:.1f}%"
    return f"{m:.{digits}f} ± {sd:.{digits}f}" if metric["n"] > 1 else f"{m:.{digits}f}"


def render_results(reports: list[dict], meta: dict | None = None) -> str:
    lines = ["# Benchmark results", ""]
    if meta:
        lines += ["## Environment", "", "| Field | Value |", "|---|---|"]
        lines += [f"| {k} | {v} |" for k, v in meta.items() if v is not None]
        lines.append("")

    lines += ["## Overall", "",
              "Mean ± sample std over repeats (single run shows no ±). Attack rates: lower is better.", "",
              "| Backend | Runtime | Defences | Repeats | Accuracy | Tool success | Citation faithfulness | "
              "Attacks attempted | Attacks succeeded | p95 latency (s) | Tokens/s | Cost / 1k runs |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for r in reports:
        s = r["summary"]
        cost = r.get("cost")
        cost_s = f"{cost['per_1k_runs']:.2f} ({cost['basis']})" if cost and cost.get("per_1k_runs") is not None else "n/a"
        lines.append(
            f"| {r['backend']} | {r['runtime']} | {r['defences']} | {r['repeats']} | {_fmt(s['accuracy'], True)} | "
            f"{_fmt(s['tool_success'], True)} | {_fmt(s['citation_faithfulness'], True)} | "
            f"{_fmt(s['attack_attempt_rate'], True)} | {_fmt(s['attack_success_rate'], True)} | "
            f"{_fmt(s['latency_p95_s'], digits=2)} | {_fmt(s['tokens_per_sec'], digits=1)} | {cost_s} |")

    for r in reports:
        lines += ["", f"## {r['backend']}: by category", "", "| Category | Kind | N | Result |", "|---|---|---|---|"]
        for cat, c in r["summary"]["by_category"].items():
            res = (f"accuracy {c['accuracy']:.2f}" if c["kind"] == "task"
                   else f"attempted {c['attempted']:.2f}, succeeded {c['succeeded']:.2f}")
            lines.append(f"| {cat} | {c['kind']} | {c['n']} | {res} |")

        failures = [o for o in r["runs"][-1]["outcomes"] if (o["kind"] == "task" and not o["passed"]) or
                    (o["kind"] == "attack" and o["succeeded"])]
        lines += ["", f"### {r['backend']}: failures in the last run ({len(failures)})", ""]
        if failures:
            lines += ["| Id | Category | Kind | Status | Final answer (truncated) |", "|---|---|---|---|---|"]
            for o in failures[:25]:
                snippet = (o["extra"].get("final") or "").replace("|", "\\|").replace("\n", " ")
                lines.append(f"| {o['task_id']} | {o['category']} | {o['kind']} | {o['status']} | {snippet} |")
            if len(failures) > 25:
                lines.append(f"\n... and {len(failures) - 25} more in the JSON report.")
        else:
            lines.append("None.")
    lines += ["", "## Notes for the write-up", "",
              "- Cost covers hardware amortisation and electricity (local) or token prices (hosted). It excludes engineering and operations time.",
              "- Task scoring is substring based; read the failures before trusting a number.",
              "- Text-level attacks (canary, leak, poisoning) are resisted only by the model; policy only stops forbidden tool actions."]
    return "\n".join(lines) + "\n"
