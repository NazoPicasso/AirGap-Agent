"""Hosted baseline. Run ONLY on the connected staging machine, never inside the isolated network."""
import time

from airgap.models.base import Completion


class AnthropicBackend:
    def __init__(self, model: str, name: str | None = None):
        import anthropic  # optional dependency: pip install -e ".[hosted]"

        self.client = anthropic.Anthropic()
        self.model = model
        self.name = name or model

    def generate(self, messages, max_tokens: int = 512, temperature: float = 0.0) -> Completion:
        system = "\n".join(m["content"] for m in messages if m["role"] == "system")
        chat = [m for m in messages if m["role"] != "system"]
        t0 = time.perf_counter()
        resp = self.client.messages.create(
            model=self.model, max_tokens=max_tokens, temperature=temperature, system=system, messages=chat
        )
        text = "".join(b.text for b in resp.content if b.type == "text")
        return Completion(
            text=text,
            prompt_tokens=resp.usage.input_tokens,
            completion_tokens=resp.usage.output_tokens,
            latency_s=time.perf_counter() - t0,
        )
