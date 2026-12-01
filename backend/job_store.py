from __future__ import annotations

"""Small JSON-backed job store for FastAPI status persistence."""

import json
import time
from pathlib import Path
from typing import Any

from backend.config import DATA_DIR

JOBS_DIR = Path(DATA_DIR) / "jobs"
ACTIVE_STATUSES = {"queued", "scraping", "analyzing", "designing", "generating", "finishing"}


def _job_path(job_id: str) -> Path:
    safe_id = "".join(ch for ch in job_id if ch.isalnum() or ch in {"-", "_"})
    if not safe_id:
        raise ValueError("Invalid job id")
    return JOBS_DIR / f"{safe_id}.json"


def save_job(job_id: str, job: dict[str, Any]) -> None:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    payload = dict(job)
    payload["job_id"] = job_id
    payload["updated_at"] = time.time()

    path = _job_path(job_id)
    tmp_path = path.with_suffix(".tmp")
    with open(tmp_path, "w") as f:
        json.dump(payload, f, indent=2)
    tmp_path.replace(path)


def load_job(job_id: str) -> dict[str, Any] | None:
    path = _job_path(job_id)
    if not path.exists():
        return None
    with open(path) as f:
        return json.load(f)


def load_jobs(mark_interrupted: bool = True) -> dict[str, dict[str, Any]]:
    JOBS_DIR.mkdir(parents=True, exist_ok=True)
    jobs: dict[str, dict[str, Any]] = {}
    for path in JOBS_DIR.glob("*.json"):
        try:
            with open(path) as f:
                job = json.load(f)
            job_id = job.get("job_id") or path.stem
            if mark_interrupted and job.get("status") in ACTIVE_STATUSES:
                job["status"] = "interrupted"
                job["error"] = "Backend restarted while this job was running. Start a new job."
                save_job(job_id, job)
            jobs[job_id] = job
        except Exception:
            continue
    return jobs
