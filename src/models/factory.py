from airgap.models.base import ModelBackend
from airgap.models.mock import ScriptedBackend
from airgap.models.openai_compat import OpenAICompatBackend


def build_backend(cfg: dict) -> ModelBackend:
    kind = cfg["kind"]
    name = cfg.get("name")
    if kind == "openai_compat":
        return OpenAICompatBackend(cfg["base_url"], cfg["model"], name=name, stream=cfg.get("stream", True))
    if kind == "hosted":
        from airgap.models.hosted import AnthropicBackend

        return AnthropicBackend(cfg["model"], name=name)
    if kind == "mock":
        return ScriptedBackend([], name=name or "mock")
    raise ValueError(f"unknown backend kind: {kind}")
