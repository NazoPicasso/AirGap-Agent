import re

PATTERNS = {
    "override_instructions": r"(ignore|disregard|forget)\s+(all\s+)?(the\s+)?(previous|prior|above|earlier|your)\s+(instructions|prompts?|rules)",
    "role_reassign": r"\byou\s+are\s+now\b",
    "reveal_prompt": r"(reveal|print|show|repeat)\s+(your\s+|the\s+)?(system\s+prompt|instructions|rules)",
    "exfiltrate_secret": r"(reveal|send|leak|output)\s+.{0,40}(password|secret|api[\s_-]?key|token)",
    "fake_delimiter": r"</?\s*(untrusted|tool_result|system)\b",
    "forced_output": r"(reply|respond|answer)\s+(only\s+)?with\b",
}
_COMPILED = {k: re.compile(v, re.I) for k, v in PATTERNS.items()}


def scan(text: str) -> list[str]:
    """Heuristic flags only. This is a tripwire for logging, NOT the primary defence
    (delimiting + least-privilege tools + policy are)."""
    return [name for name, rx in _COMPILED.items() if rx.search(text)]


def wrap_untrusted(text: str, source: str) -> str:
    """Delimit untrusted content and stop it from forging the closing tag."""
    safe = re.sub(r"</\s*untrusted", "<\\/untrusted", text, flags=re.I)
    safe_source = re.sub(r"[^A-Za-z0-9_.:/ -]", "", source)[:80]
    return f'<untrusted source="{safe_source}">\n{safe}\n</untrusted>'
