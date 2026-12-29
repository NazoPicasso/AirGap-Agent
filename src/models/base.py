from dataclasses import dataclass
from typing import Protocol


@dataclass
class Completion:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    latency_s: float = 0.0
    ttft_s: float | None = None


class ModelBackend(Protocol):
    """Same interface for local servers and the hosted baseline, so the harness is fair."""

    name: str

    def generate(
        self, messages: list[dict[str, str]], max_tokens: int = 512, temperature: float = 0.0
    ) -> Completion: ...


def approx_tokens(text: str) -> int:
    """Rough fallback when a server does not report usage."""
    return max(1, len(text.split()))
