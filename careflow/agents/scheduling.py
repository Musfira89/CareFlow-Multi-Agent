"""Scheduling Agent — picks the best slot and books it via tools.

Division of labour (the pattern that makes agent+tools reliable):
  - the LLM does the FUZZY part: matching "mornings next week" to a concrete
    slot from the real availability list
  - deterministic TOOLS do the CRITICAL part: the actual booking, which is
    idempotent at the database level (UNIQUE constraint on request_id)

The model never writes to the database directly — it only chooses.
"""

from __future__ import annotations

import sqlite3

from ..database import available_slots, book_appointment
from ..llm import call_llm_json
from ..models import PatientRequest


async def pick_slot(request: PatientRequest, slots: list[str]) -> dict:
    """LLM chooses the best available slot for the patient's preference."""
    slot_list = "\n".join(f"- {s}" for s in slots)
    preference = request.preferred_time or "no preference stated"
    prompt = f"""You are a clinic scheduling assistant.

Patient request: {request.reason_summary}
Patient's time preference: {preference}

AVAILABLE SLOTS (you MUST choose exactly one from this list, verbatim):
{slot_list}

Rules:
- Pick the earliest slot that reasonably matches the preference.
- If nothing matches the preference, pick the earliest available slot and say so.

Respond in JSON with exactly:
{{"slot": "<one slot copied exactly from the list>",
  "note": "<one short sentence for the patient about this choice>"}}
"""
    data = await call_llm_json(prompt)
    return {"slot": str(data.get("slot", "")).strip(), "note": str(data.get("note", "")).strip()}


async def run_scheduling(conn: sqlite3.Connection, request: PatientRequest) -> dict | None:
    """Full scheduling flow: list slots -> LLM picks -> tool books (idempotent).

    Returns booking info, or None if no slots are available.
    """
    slots = available_slots(conn, limit=15)
    if not slots:
        return None

    choice = await pick_slot(request, slots)

    # Guardrail: the model must return a slot that actually exists.
    if choice["slot"] not in slots:
        choice = {"slot": slots[0], "note": "Assigned the earliest available slot."}

    booking = book_appointment(
        conn,
        request_id=request.id,
        slot=choice["slot"],
        patient=request.patient_name,
        note=choice["note"],
    )
    booking["note"] = choice["note"]
    return booking
