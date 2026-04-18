from __future__ import annotations
import io
import uuid
from typing import Any, Dict
import pandas as pd
from userjourney.pipeline import run_full_pipeline
from userjourney.visualization import UserJourneyPlot
from app.core.store import JOB_STORE

def run_analysis_from_bytes(content: bytes, filename: str) -> str:
    job_id = str(uuid.uuid4())
    JOB_STORE[job_id] = {"status": "running", "filename": filename}
    try:
        df = pd.read_csv(io.BytesIO(content), encoding="utf-8")
        result = run_full_pipeline(df)
        JOB_STORE[job_id] = {
            "status": "completed",
            "filename": filename,
            "result": result,
        }
    except Exception as exc:
        JOB_STORE[job_id] = {"status": "failed", "filename": filename, "error": str(exc)}
    return job_id

def get_journey(job_id: str, session_id: str) -> Dict[str, Any] | None:
    job = JOB_STORE.get(job_id)
    if not job or job.get("status") != "completed":
        return None
    for journey in job["result"]["journeys_clean"]:
        if journey["session_id"] == session_id:
            return journey
    return None

def get_plot(job_id: str, session_id: str) -> Dict[str, Any] | None:
    journey = get_journey(job_id, session_id)
    if not journey:
        return None
    plot = UserJourneyPlot(journey)
    plot.add_stage_bands().add_timeline().add_pain_point_markers().add_emotion_trace()
    return plot.to_json()
