"""CareFlow REST API — the agents exposed as a proper backend service.

This is the production shape: the AI logic lives behind HTTP endpoints, so any
frontend (Next.js, mobile, another service) can drive it. The Streamlit app
remains as a quick internal demo; this API is what a real product would ship.

Run with:  uvicorn api:app --reload --port 8000
Docs at:   http://localhost:8000/docs  (FastAPI auto-generates them)
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from careflow.agents.insights import write_weekly_summary
from careflow.database import (
    appointment_for_request,
    approve_followup,
    compute_metrics,
    followups_for_request,
    get_connection,
    load_audit,
    load_requests,
    log_action,
    save_request,
    seed_demo_data,
    update_status,
)
from careflow.graph import process_request
from careflow.models import Status

app = FastAPI(title="CareFlow API", version="1.0")

# Allow the Next.js dev server (and demo hosts) to call us.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.on_event("startup")
def _seed() -> None:
    conn = get_connection()
    try:
        seed_demo_data(conn)
    finally:
        conn.close()


# ---------- schemas ----------

class NewRequestIn(BaseModel):
    patient_name: str = Field(..., min_length=1)
    contact: str = Field(..., min_length=1)
    message: str = Field(..., min_length=1)


class StatusIn(BaseModel):
    status: Status


# ---------- endpoints ----------

@app.post("/api/requests")
async def create_request(body: NewRequestIn) -> dict:
    """Run the full multi-agent pipeline on a new patient message."""
    request = await process_request(body.patient_name, body.contact, body.message)

    conn = get_connection()
    try:
        save_request(conn, request)
        log_action(conn, request.id, "intake_agent", "intake_extracted", request.reason_summary)
        log_action(
            conn, request.id, "routing_agent", "routed",
            f"type={request.request_type.value}, urgency={request.urgency.value}, "
            f"queue={request.queue.value}, escalate={request.escalate}",
        )
        booking = appointment_for_request(conn, request.id)
        if booking:
            log_action(conn, request.id, "scheduling_agent", "booked", booking["slot"])
        followups = followups_for_request(conn, request.id)
    finally:
        conn.close()

    return {
        "request": request.model_dump(),
        "appointment": booking,
        "followups": followups,
    }


@app.get("/api/requests")
def list_requests() -> list[dict]:
    conn = get_connection()
    try:
        return [r.model_dump() for r in load_requests(conn)]
    finally:
        conn.close()


@app.get("/api/requests/{request_id}")
def get_request(request_id: str) -> dict:
    conn = get_connection()
    try:
        match = [r for r in load_requests(conn) if r.id == request_id]
        if not match:
            raise HTTPException(status_code=404, detail="Request not found")
        return {
            "request": match[0].model_dump(),
            "appointment": appointment_for_request(conn, request_id),
            "followups": followups_for_request(conn, request_id),
            "audit": load_audit(conn, request_id),
        }
    finally:
        conn.close()


@app.post("/api/requests/{request_id}/status")
def set_status(request_id: str, body: StatusIn) -> dict:
    conn = get_connection()
    try:
        update_status(conn, request_id, body.status, actor="front_desk_user")
    finally:
        conn.close()
    return {"ok": True, "status": body.status.value}


@app.post("/api/followups/{followup_id}/approve")
def approve(followup_id: int) -> dict:
    conn = get_connection()
    try:
        approve_followup(conn, followup_id)
    finally:
        conn.close()
    return {"ok": True, "note": "Approved (sending simulated in demo)"}


@app.get("/api/metrics")
def metrics() -> dict:
    conn = get_connection()
    try:
        return compute_metrics(conn)
    finally:
        conn.close()


@app.post("/api/insights/summary")
async def insights_summary() -> dict:
    conn = get_connection()
    try:
        data = compute_metrics(conn)
    finally:
        conn.close()
    return {"summary": await write_weekly_summary(data), "metrics": data}
