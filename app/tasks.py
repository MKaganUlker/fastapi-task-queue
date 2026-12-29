"""Background jobs. Each job is idempotent: running it twice on the same input gives the same result."""

import csv
import io
import time
from collections import defaultdict

from app.celery_app import celery


class TransientError(Exception):
    """A failure worth retrying (e.g. a dependency timed out)."""


def summarise(rows: list[dict]) -> dict:
    totals: dict[str, float] = defaultdict(float)
    for r in rows:
        totals[r["category"]] += float(r["amount"])
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(["category", "total"])
    for cat in sorted(totals):
        w.writerow([cat, f"{totals[cat]:.2f}"])
    return {"rows": len(rows), "totals": {k: round(v, 2) for k, v in sorted(totals.items())}, "csv": buf.getvalue()}


@celery.task(
    bind=True,
    autoretry_for=(TransientError,),
    retry_backoff=True,  # 1s, 2s, 4s ... between attempts
    retry_backoff_max=60,
    retry_jitter=True,
    max_retries=3,
)
def build_report(self, rows: list[dict], fail_times: int = 0, delay: float = 0.0) -> dict:
    """Builds a per-category CSV report.

    fail_times and delay exist only to demonstrate retries and progress in tests and demos.
    """
    if self.request.retries < fail_times:
        raise TransientError(f"simulated failure {self.request.retries + 1}")
    total = len(rows)
    for i in range(total):
        if delay:
            time.sleep(delay)
        if i % 100 == 0 or i == total - 1:
            self.update_state(state="PROGRESS", meta={"done": i + 1, "total": total})
    return summarise(rows)


@celery.task
def cleanup_old_reports() -> str:
    """Periodic job (Celery beat). Results expire via result_expires; this records the sweep."""
    return "ok"
