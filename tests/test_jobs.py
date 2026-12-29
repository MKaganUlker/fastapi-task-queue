import os
import time

from fastapi.testclient import TestClient

from app.main import app
from app.tasks import TransientError, build_report, cleanup_old_reports, summarise

client = TestClient(app)
ROWS = [
    {"category": "books", "amount": 10.5},
    {"category": "games", "amount": 20},
    {"category": "books", "amount": 4.5},
]


def test_summarise_totals_and_csv():
    out = summarise(ROWS)
    assert out["rows"] == 3
    assert out["totals"] == {"books": 15.0, "games": 20.0}
    assert out["csv"] == "category,total\nbooks,15.00\ngames,20.00\n"


def test_report_is_idempotent():
    assert build_report.apply(args=[ROWS]).get() == build_report.apply(args=[ROWS]).get()


def test_transient_errors_are_retried_then_succeed(monkeypatch):
    monkeypatch.setattr(build_report, "retry_backoff", False)
    res = build_report.apply(args=[ROWS], kwargs={"fail_times": 2})
    assert res.successful()
    assert res.get()["rows"] == 3


def test_gives_up_after_max_retries(monkeypatch):
    monkeypatch.setattr(build_report, "retry_backoff", False)
    res = build_report.apply(args=[ROWS], kwargs={"fail_times": 10})
    assert res.failed()
    assert isinstance(res.result, TransientError)


def test_api_job_lifecycle():
    r = client.post("/jobs", json={"rows": ROWS})
    assert r.status_code == 202
    job = client.get(r.json()["status_url"]).json()
    assert job["state"] == "SUCCESS"
    assert job["result"]["totals"]["books"] == 15.0
    report = client.get(job["report_url"])
    assert report.headers["content-type"].startswith("text/csv")
    assert report.text == "category,total\nbooks,15.00\ngames,20.00\n"


def test_missing_report_and_bad_ids_are_rejected():
    assert client.get("/jobs/00000000-0000-4000-8000-000000000000/report.csv").status_code == 404
    assert client.get("/jobs/..%5Csecret/report.csv").status_code == 422


def test_cleanup_deletes_only_old_reports(report_dir):
    old, new, other = report_dir / "old.csv", report_dir / "new.csv", report_dir / "keep.txt"
    for f in (old, new, other):
        f.write_text("x")
    two_hours_ago = time.time() - 7200
    os.utime(old, (two_hours_ago, two_hours_ago))
    os.utime(other, (two_hours_ago, two_hours_ago))
    assert cleanup_old_reports.apply().get() == 1
    assert sorted(p.name for p in report_dir.iterdir()) == ["keep.txt", "new.csv"]


def test_api_rejects_empty_and_bad_rows():
    assert client.post("/jobs", json={"rows": []}).status_code == 422
    assert client.post("/jobs", json={"rows": [{"category": "", "amount": 1}]}).status_code == 422
    assert client.post("/jobs", json={"rows": [{"category": "a", "amount": "x"}]}).status_code == 422


def test_unknown_job_is_pending():
    assert client.get("/jobs/does-not-exist").json()["state"] == "PENDING"
