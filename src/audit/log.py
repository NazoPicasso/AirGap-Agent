import hashlib
import json
import threading
from datetime import datetime, timezone
from pathlib import Path

GENESIS = "0" * 64


def _digest(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True, default=str).encode()).hexdigest()


class AuditLog:
    """Append-only, hash-chained JSONL. Tampering with any earlier line breaks verify().
    Single-process writer: run the gateway with one worker."""

    def __init__(self, path: Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()

    def _last_hash(self) -> str:
        if not self.path.exists():
            return GENESIS
        lines = self.path.read_text().strip().splitlines()
        return json.loads(lines[-1])["hash"] if lines else GENESIS

    def write(self, run_id: str, event: str, data: dict) -> None:
        with self._lock:
            rec = {
                "ts": datetime.now(timezone.utc).isoformat(),
                "run_id": run_id,
                "event": event,
                "data": data,
                "prev": self._last_hash(),
            }
            rec["hash"] = _digest(rec)
            with self.path.open("a") as f:
                f.write(json.dumps(rec, sort_keys=True, default=str) + "\n")

    def verify(self) -> bool:
        if not self.path.exists():
            return True
        prev = GENESIS
        for line in self.path.read_text().splitlines():
            rec = json.loads(line)
            h = rec.pop("hash")
            if rec["prev"] != prev or _digest(rec) != h:
                return False
            prev = h
        return True
