# fastapi-task-queue

[![ci](https://github.com/MKaganUlker/fastapi-task-queue/actions/workflows/ci.yml/badge.svg)](https://github.com/MKaganUlker/fastapi-task-queue/actions/workflows/ci.yml)

Long-running work moved out of the request path: a **FastAPI** endpoint accepts a job,
**Celery** runs it on a worker through **Redis**, and the client polls for progress and the result.

```mermaid
sequenceDiagram
    participant C as Client
    participant A as FastAPI
    participant R as Redis
    participant W as Celery worker
    C->>A: POST /jobs
    A->>R: enqueue
    A-->>C: 202 and a job id
    R->>W: job
    W->>R: progress, then the result
    Note over W: CSV saved to a shared volume
    C->>A: GET /jobs/{id}
    A-->>C: state and progress
    C->>A: GET /jobs/{id}/report.csv
    A-->>C: the file
```

Celery beat runs next to this and has old reports deleted.

## Behaviour

| Concern | How it is handled |
|---|---|
| Slow work | `POST /jobs` returns `202` with a job id immediately |
| Progress | The task reports `PROGRESS` with `done/total`; `GET /jobs/{id}` shows it |
| Flaky dependencies | `TransientError` is retried with exponential backoff and jitter, at most 3 times |
| Worker crash | `acks_late` + `reject_on_worker_lost`: the message goes back to the queue |
| Fairness | `prefetch_multiplier=1`, so one worker does not hoard long jobs |
| Runaway jobs | soft and hard time limits |
| Cancel | `DELETE /jobs/{id}` revokes the task |
| Result file | The worker saves the CSV to a shared volume (write, then rename); `GET /jobs/{id}/report.csv` downloads it |
| Periodic work | Celery beat runs a cleanup every 10 minutes that deletes reports older than an hour, when their Redis result expires too |
| Health | `/health` answers `503 degraded` when the broker is down instead of crashing |
| Idempotency | The report is a pure function of its input, so a retried job gives the same result |

## Monitoring

![Grafana dashboard under load](docs/dashboard.png)

```bash
docker compose -f docker-compose.yml -f compose.monitoring.yml up -d --build
docker compose exec worker python -m app.demo_load      # a few hundred jobs, some fail on purpose
```

Grafana is at http://localhost:3000. Three alerts, each for something a person has to act on:

| Alert | When | Stays quiet when |
|---|---|---|
| `NoWorkers` | Nobody takes jobs for a minute, or the measurements themselves are missing | A worker restarts |
| `QueueKeepsGrowing` | More than 100 jobs wait and the queue is not getting shorter | A burst is already being worked off |
| `JobsFail` | Over 5% fail even after their retries | Retries do their work |

The rules are tested against made-up histories (`monitoring/alerts_test.yml`). CI also puts the stack under load, checks
that the numbers arrive, stops the worker and waits until the alert really fires.

## Run

```bash
docker compose up --build        # api on :8000, worker, beat, redis
curl -X POST localhost:8000/jobs -H 'content-type: application/json' \
     -d '{"rows":[{"category":"books","amount":12.5}]}'
curl localhost:8000/jobs/<id>
curl -O localhost:8000/jobs/<id>/report.csv
```

Tests run in Celery eager mode with in-memory transports, so they need no Redis:

```bash
pip install -r requirements-dev.txt
pytest -q
```

CI (GitHub Actions, free) also runs an integration job with a real Redis service and a
real worker, sending a job that fails once and succeeds on retry. A third job starts the whole
Docker Compose stack, sends a job through the API, downloads the report, waits for beat to have it deleted
(with short retention) and checks that every service stays up.

## How it was built

Written with AI coding agents (Claude Code).
