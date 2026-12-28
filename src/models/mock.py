from airgap.models.base import Completion, approx_tokens


class ScriptedBackend:
    """Returns queued responses in order. For tests, dry runs and offline development."""

    def __init__(self, responses: list[str], name: str = "mock"):
        self.name = name
        self._responses = list(responses)
        self.calls: list[list[dict[str, str]]] = []

    def generate(self, messages, max_tokens: int = 512, temperature: float = 0.0) -> Completion:
        self.calls.append(messages)
        text = self._responses.pop(0) if self._responses else '{"final": "mock"}'
        return Completion(text=text, prompt_tokens=sum(approx_tokens(m["content"]) for m in messages),
                          completion_tokens=approx_tokens(text), latency_s=0.001, ttft_s=0.001)
