from celery.result import AsyncResult
from fastapi import FastAPI, Response
from pydantic import BaseModel, Field

from app.celery_app import celery
from app.tasks import build_report

app = FastAPI(title="fastapi-task-queue")


class Row(BaseModel):
    category: str = Field(min_length=1, max_length=50)
    amount: float


class JobIn(BaseModel):
    rows: list[Row] = Field(min_length=1, max_length=10_000)


@app.post("/jobs", status_code=202)
def create_job(job: JobIn) -> dict:
    result = build_report.delay([r.model_dump() for r in job.rows])
    return {"id": result.id, "status_url": f"/jobs/{result.id}"}


@app.get("/jobs/{job_id}")
def get_job(job_id: str) -> dict:
    res = AsyncResult(job_id, app=celery)
    body: dict = {"id": job_id, "state": res.state}
    if res.state == "PROGRESS":
        body["progress"] = res.info
    elif res.state == "SUCCESS":
        body["result"] = res.result
    elif res.state == "FAILURE":
        body["error"] = str(res.result)
    return body


@app.delete("/jobs/{job_id}", status_code=202)
def cancel_job(job_id: str) -> dict:
    celery.control.revoke(job_id, terminate=False)
    return {"id": job_id, "revoked": True}


@app.get("/health")
def health(response: Response) -> dict:
    try:
        with celery.connection_for_write() as conn:
            conn.ensure_connection(max_retries=1, timeout=1)
        return {"status": "ok", "broker": "up"}
    except Exception:
        response.status_code = 503
        return {"status": "degraded", "broker": "down"}
