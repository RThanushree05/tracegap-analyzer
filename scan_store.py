"""Bounded process-local scan storage."""
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock
from uuid import uuid4


@dataclass
class Scan:
    result: dict
    sources: dict
    candidates: dict = field(default_factory=dict)
    embeddings: list | None = None
    ai_actions: int = 0
    ai_responses: int = 0
    reported_tokens: int = 0
    unmetered: int = 0


scans = OrderedDict()
lock = Lock()


def save_scan(result, sources):
    scan_id = uuid4().hex
    result.update(scanId=scan_id, scannedAt=datetime.now(timezone.utc).isoformat())
    with lock:
        scans[scan_id] = Scan(result, sources)
        if len(scans) > 8:
            scans.popitem(last=False)
    return result


def get_scan(scan_id):
    with lock:
        return scans.get(scan_id)
