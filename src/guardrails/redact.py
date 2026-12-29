import re

_RULES = [
    re.compile(r"sk-[A-Za-z0-9_\-]{16,}"),
    re.compile(r"Bearer\s+[A-Za-z0-9._\-]{16,}", re.I),
    re.compile(r"(?i)\b(api[_-]?key|token|password|secret)\b\s*[:=]\s*\S+"),
]


def redact(text: str) -> str:
    for rx in _RULES:
        text = rx.sub("[REDACTED]", text)
    return text
