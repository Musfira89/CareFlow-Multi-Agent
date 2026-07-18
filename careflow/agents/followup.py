"""Follow-up Agent — drafts patient messages that a HUMAN approves before send.

Human-in-the-loop by design: the agent writes, staff approves. Nothing is ever
sent automatically. (In this demo "send" is simulated; a real deployment would
plug SMS/email into the approval step.)
"""

from __future__ import annotations

from ..llm import call_llm_json
from ..models import PatientRequest


async def draft_confirmation(request: PatientRequest, slot: str, note: str) -> str:
    """Draft an appointment-confirmation message for the patient."""
    prompt = f"""You are writing a short appointment confirmation message for a clinic.

Patient name: {request.patient_name}
Appointment slot: {slot}
Scheduling note: {note}
Their original request (context): {request.reason_summary}

Rules:
- 2-4 sentences, warm and professional.
- Confirm the date/time clearly and ask them to reply if it doesn't work.
- OPERATIONS ONLY: no medical advice, no clinical statements of any kind.

Respond in JSON with exactly: {{"message": "<the message>"}}
"""
    data = await call_llm_json(prompt, temperature=0.4)
    return str(data.get("message", "")).strip()


async def draft_escalation_ack(request: PatientRequest) -> str:
    """Draft an acknowledgement for escalated requests (a human will handle)."""
    prompt = f"""You are writing a short acknowledgement message for a clinic patient
whose request has been passed to our staff for personal review.

Patient name: {request.patient_name}
Their request (context): {request.reason_summary}

Rules:
- 2-3 sentences. Reassure them a staff member will contact them soon.
- Do NOT give any medical advice, opinion, or urgency assessment.
- If their situation worsens they should call the clinic or local emergency services.

Respond in JSON with exactly: {{"message": "<the message>"}}
"""
    data = await call_llm_json(prompt, temperature=0.4)
    return str(data.get("message", "")).strip()
