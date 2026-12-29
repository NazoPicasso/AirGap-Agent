"""Backend for any server exposing the OpenAI-compatible /v1/chat/completions API.

vLLM, Ollama (/v1), and llama.cpp's llama-server all do, so one adapter covers the local stack.
"""
import json
import time

import httpx

from airgap.models.base import Completion, approx_tokens


class OpenAICompatBackend:
    def __init__(
        self,
        base_url: str,
        model: str,
        name: str | None = None,
        api_key: str | None = None,
        timeout: float = 300.0,
        stream: bool = True,
    ):
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.name = name or model
        self.api_key = api_key
        self.timeout = timeout
        self.stream = stream

    def generate(self, messages, max_tokens: int = 512, temperature: float = 0.0) -> Completion:
        url = f"{self.base_url}/chat/completions"
        payload = {
            "model": self.model,
            "messages": messages,
            "max_tokens": max_tokens,
            "temperature": temperature,
            "stream": self.stream,
        }
        if self.stream:
            payload["stream_options"] = {"include_usage": True}
        headers = {"Authorization": f"Bearer {self.api_key}"} if self.api_key else {}

        t0 = time.perf_counter()
        if not self.stream:
            r = httpx.post(url, json=payload, headers=headers, timeout=self.timeout)
            r.raise_for_status()
            body = r.json()
            text = body["choices"][0]["message"]["content"] or ""
            usage = body.get("usage") or {}
            return self._completion(text, usage, messages, time.perf_counter() - t0, None)

        parts: list[str] = []
        usage: dict = {}
        ttft: float | None = None
        with httpx.Client(timeout=self.timeout) as client:
            with client.stream("POST", url, json=payload, headers=headers) as r:
                r.raise_for_status()
                for line in r.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line[5:].strip()
                    if data == "[DONE]":
                        break
                    obj = json.loads(data)
                    if obj.get("usage"):
                        usage = obj["usage"]
                    for choice in obj.get("choices", []):
                        delta = (choice.get("delta") or {}).get("content")
                        if delta:
                            if ttft is None:
                                ttft = time.perf_counter() - t0
                            parts.append(delta)
        return self._completion("".join(parts), usage, messages, time.perf_counter() - t0, ttft)

    def _completion(self, text, usage, messages, latency, ttft) -> Completion:
        return Completion(
            text=text,
            prompt_tokens=usage.get("prompt_tokens") or sum(approx_tokens(m["content"]) for m in messages),
            completion_tokens=usage.get("completion_tokens") or approx_tokens(text),
            latency_s=latency,
            ttft_s=ttft,
        )
