"""Sends a job through real Redis to a running worker and waits for the result (used by CI)."""

import sys
import time

from app.tasks import build_report

rows = [{"category": "a", "amount": 1.0}] * 250 + [{"category": "b", "amount": 2.0}] * 50
res = build_report.delay(rows, fail_times=1)  # first attempt fails, the retry succeeds
deadline = time.time() + 60
while not res.ready():
    if time.time() > deadline:
        sys.exit(f"timeout, last state {res.state}")
    time.sleep(0.5)
out = res.get()
assert res.state == "SUCCESS", res.state
assert out["totals"] == {"a": 250.0, "b": 100.0}, out
print("smoke ok:", out["totals"])
