from fastapi.testclient import TestClient

from app.main import app
from app.tasks import TransientError, build_report, summarise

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


def test_api_rejects_empty_and_bad_rows():
    assert client.post("/jobs", json={"rows": []}).status_code == 422
    assert client.post("/jobs", json={"rows": [{"category": "", "amount": 1}]}).status_code == 422
    assert client.post("/jobs", json={"rows": [{"category": "a", "amount": "x"}]}).status_code == 422


def test_unknown_job_is_pending():
    assert client.get("/jobs/does-not-exist").json()["state"] == "PENDING"
