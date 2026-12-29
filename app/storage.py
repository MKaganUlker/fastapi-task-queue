"""Report files on a volume shared by the API and the workers."""

import os
import time
import uuid
from pathlib import Path

RETENTION_SECONDS = int(os.getenv("REPORT_RETENTION_SECONDS", "3600"))


def reports_dir() -> Path:
    path = Path(os.getenv("REPORT_DIR", "reports"))
    path.mkdir(parents=True, exist_ok=True)
    return path


def report_path(job_id: str) -> Path:
    """Only real job ids become file names, so a request cannot reach outside the folder."""
    return reports_dir() / f"{uuid.UUID(job_id)}.csv"


def save_report(job_id: str, content: str) -> None:
    """Write then rename: a reader never sees half a file, and a retried job simply overwrites."""
    target = report_path(job_id)
    tmp = target.with_suffix(f".{uuid.uuid4().hex}.tmp")
    tmp.write_text(content, encoding="utf-8", newline="")
    tmp.replace(target)


def delete_older_than(seconds: float) -> int:
    """Removes finished reports and leftovers of crashed writes. Returns how many files went."""
    limit = time.time() - seconds
    removed = 0
    for path in reports_dir().iterdir():
        if path.suffix in {".csv", ".tmp"} and path.stat().st_mtime < limit:
            path.unlink(missing_ok=True)
            removed += 1
    return removed
