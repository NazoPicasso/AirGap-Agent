"""Tiny dependency-free Prometheus text exposition (counters + histograms)."""
import threading

DEFAULT_BUCKETS = (0.1, 0.25, 0.5, 1, 2.5, 5, 10, 30, 60, 120)


def _esc(v: str) -> str:
    return str(v).replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


def _labels(names: tuple, values: tuple, extra: str = "") -> str:
    parts = [f'{n}="{_esc(v)}"' for n, v in zip(names, values)]
    if extra:
        parts.append(extra)
    return "{" + ",".join(parts) + "}" if parts else ""


class Counter:
    def __init__(self, name: str, help_: str, labelnames: tuple = ()):
        self.name, self.help, self.labelnames = name, help_, labelnames
        self._values: dict[tuple, float] = {}
        self._lock = threading.Lock()

    def inc(self, amount: float = 1.0, **labels) -> None:
        key = tuple(labels[n] for n in self.labelnames)
        with self._lock:
            self._values[key] = self._values.get(key, 0.0) + amount

    def render(self) -> list[str]:
        out = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} counter"]
        with self._lock:
            items = sorted(self._values.items())
        out += [f"{self.name}{_labels(self.labelnames, k)} {v:g}" for k, v in items]
        return out


class Histogram:
    def __init__(self, name: str, help_: str, buckets: tuple = DEFAULT_BUCKETS):
        self.name, self.help, self.buckets = name, help_, tuple(sorted(buckets))
        self._counts = [0] * len(self.buckets)
        self._sum, self._n = 0.0, 0
        self._lock = threading.Lock()

    def observe(self, value: float) -> None:
        with self._lock:
            self._sum += value
            self._n += 1
            for i, b in enumerate(self.buckets):
                if value <= b:
                    self._counts[i] += 1

    def render(self) -> list[str]:
        out = [f"# HELP {self.name} {self.help}", f"# TYPE {self.name} histogram"]
        with self._lock:
            for b, c in zip(self.buckets, self._counts):
                out.append(f'{self.name}_bucket{{le="{b:g}"}} {c}')
            out += [f'{self.name}_bucket{{le="+Inf"}} {self._n}', f"{self.name}_sum {self._sum:g}",
                    f"{self.name}_count {self._n}"]
        return out


class AirGapMetrics:
    def __init__(self):
        self.requests = Counter("airgap_requests_total", "Agent runs by final status", ("status",))
        self.run_seconds = Histogram("airgap_run_seconds", "Wall-clock seconds per agent run")
        self.tokens = Counter("airgap_tokens_total", "Tokens processed", ("type",))
        self.tool_calls = Counter("airgap_tool_calls_total", "Tool calls by outcome", ("tool", "outcome"))
        self.injection_flags = Counter("airgap_injection_flags_total", "Heuristic injection flags raised")
        self.auth_failures = Counter("airgap_auth_failures_total", "Rejected API keys")
        self.rate_limited = Counter("airgap_rate_limited_total", "Requests rejected by the rate limiter")
        self._all = [self.requests, self.run_seconds, self.tokens, self.tool_calls, self.injection_flags,
                     self.auth_failures, self.rate_limited]

    def observe_run(self, res, wall_seconds: float) -> None:
        self.requests.inc(status=res.status)
        self.run_seconds.observe(wall_seconds)
        self.tokens.inc(res.prompt_tokens, type="prompt")
        self.tokens.inc(res.completion_tokens, type="completion")
        if res.injection_flags:
            self.injection_flags.inc(res.injection_flags)
        for c in res.tool_calls:
            outcome = "denied" if c["denied"] else "ok" if c["ok"] else "error"
            self.tool_calls.inc(tool=c["name"][:40], outcome=outcome)

    def render(self) -> str:
        lines: list[str] = []
        for m in self._all:
            lines += m.render()
        return "\n".join(lines) + "\n"
