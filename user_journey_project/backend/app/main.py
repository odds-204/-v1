from __future__ import annotations
import sys
import math
from pathlib import Path

CURRENT_DIR = Path(__file__).resolve()
PROJECT_ROOT = CURRENT_DIR.parents[2]
LIB_DIR = PROJECT_ROOT / "libs"
if str(LIB_DIR) not in sys.path:
    sys.path.insert(0, str(LIB_DIR))

from fastapi import FastAPI, UploadFile, File, HTTPException
from fastapi.encoders import jsonable_encoder
from fastapi.middleware.cors import CORSMiddleware
from app.core.store import JOB_STORE
from app.services.analysis_service import run_analysis_from_bytes, get_journey, get_plot

app = FastAPI(title="User Journey Analysis Platform", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


def sanitize_for_json(obj):
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return obj
    if isinstance(obj, dict):
        return {k: sanitize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [sanitize_for_json(v) for v in obj]
    return obj


@app.get("/")
def health():
    return {"status": "ok", "service": "user-journey-analysis"}


@app.post("/api/upload")
async def upload_csv(file: UploadFile = File(...)):
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="empty file")
    job_id = run_analysis_from_bytes(content, file.filename or "upload.csv")
    return {"job_id": job_id}


@app.get("/api/status/{job_id}")
def get_status(job_id: str):
    job = JOB_STORE.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="job not found")
    return {"job_id": job_id, "status": job.get("status"), "filename": job.get("filename"), "error": job.get("error")}


@app.get("/api/journey/{job_id}/{session_id}")
def journey_detail(job_id: str, session_id: str):
    journey = get_journey(job_id, session_id)
    if not journey:
        raise HTTPException(status_code=404, detail="journey not found")
    return sanitize_for_json(jsonable_encoder(journey))


@app.get("/api/journey/{job_id}/{session_id}/plot")
def journey_plot(job_id: str, session_id: str):
    payload = get_plot(job_id, session_id)
    if not payload:
        raise HTTPException(status_code=404, detail="journey plot not found")
    return sanitize_for_json(jsonable_encoder(payload))


@app.get("/api/batch/overview/{job_id}")
def batch_overview(job_id: str):
    job = JOB_STORE.get(job_id)
    if not job or job.get("status") != "completed":
        raise HTTPException(status_code=404, detail="job not found")
    payload = jsonable_encoder(job["result"]["final_package"])
    return sanitize_for_json(payload)


@app.get("/api/batch/network/{job_id}")
def batch_network(job_id: str):
    job = JOB_STORE.get(job_id)
    if not job or job.get("status") != "completed":
        raise HTTPException(status_code=404, detail="job not found")
    payload = {
        "payload": job["result"]["network_payload"],
        "metrics": job["result"]["network_metrics"],
    }
    return sanitize_for_json(jsonable_encoder(payload))


@app.get("/api/batch/clusters/{job_id}")
def batch_clusters(job_id: str):
    job = JOB_STORE.get(job_id)
    if not job or job.get("status") != "completed":
        raise HTTPException(status_code=404, detail="job not found")
    payload = {
        "summary": job["result"]["cluster_summary"],
        "rows": job["result"]["feature_df"].to_dict(orient="records"),
    }
    return sanitize_for_json(jsonable_encoder(payload))
