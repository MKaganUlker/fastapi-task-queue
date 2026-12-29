"""Sends a few hundred jobs of mixed size, some of which need a retry or fail for good.

docker compose exec worker python -m app.demo_load
"""

import argparse
import random
import time

from app.tasks import build_report


def main(jobs: int, seconds: float) -> None:
    rng = random.Random(7)
    for _ in range(jobs):
        rows = [{"category": "books", "amount": 1.0}] * rng.randint(10, 120)
        # Most jobs work at once, one in ten succeeds on a retry, one in fifty never does.
        fail_times = rng.choices([0, 1, 9], [88, 10, 2])[0]
        build_report.delay(rows, fail_times=fail_times, delay=0.01)
        time.sleep(seconds / jobs)
    print(f"sent {jobs} jobs")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--jobs", type=int, default=300)
    p.add_argument("--seconds", type=float, default=90)
    a = p.parse_args()
    main(a.jobs, a.seconds)
