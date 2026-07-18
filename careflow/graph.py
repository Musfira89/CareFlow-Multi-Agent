"""The multi-agent pipeline — a LangGraph state machine with routing decisions.

Phase 2 graph (drawn before coded):

                              ┌─ escalated ──────────▶ ack_draft ─▶ END
    intake ──▶ routing ───────┤
    (extract)  (decide +      ├─ appointment-type ───▶ scheduling ─▶ confirm_draft ─▶ END
                safety net)   │
                              └─ everything else ────▶ END

The ROUTING node is the supervisor's brain: its output decides which
specialist branch runs. Escalated requests skip automation (a human takes
over — we only draft a polite acknowledgement). Appointment requests flow
through the Scheduling Agent (idempotent booking tools) and get a
confirmation draft that staff must approve before it is "sent".
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import TypedDict

from langgraph.graph import END, StateGraph

from .agents.followup import draft_confirmation, draft_escalation_ack
from .agents.intake import run_intake
from .agents.routing import run_routing
from .agents.scheduling import run_scheduling
from .database import get_connection, new_id, save_followup
from .models import IntakeResult, PatientRequest, RequestType, RoutingResult, Status


class RequestState(TypedDict):
    request_id: str
    patient_name: str
    contact: str
    raw_message: str
    intake: IntakeResult | None
    routing: RoutingResult | None
    booking: dict | None
    followup_draft: str | None


# ---------- nodes ----------

async def intake_node(state: RequestState) -> dict:
    return {"intake": await run_intake(state["raw_message"])}


async def routing_node(state: RequestState) -> dict:
    assert state["intake"] is not None
    return {"routing": await run_routing(state["raw_message"], state["intake"])}


async def scheduling_node(state: RequestState) -> dict:
    """Book a slot via the Scheduling Agent (tools are idempotent)."""
    request = _to_request(state)
    conn = get_connection()
    try:
        booking = await run_scheduling(conn, request)
    finally:
        conn.close()
    return {"booking": booking}


async def confirm_draft_node(state: RequestState) -> dict:
    """Draft the appointment confirmation (human approves before send)."""
    if not state["booking"]:
        return {"followup_draft": None}
    request = _to_request(state)
    draft = await draft_confirmation(
        request, slot=state["booking"]["slot"], note=state["booking"].get("note", "")
    )
    return {"followup_draft": draft}


async def ack_draft_node(state: RequestState) -> dict:
    """Draft a human-handled acknowledgement for escalated requests."""
    request = _to_request(state)
    return {"followup_draft": await draft_escalation_ack(request)}


# ---------- routing decision (the supervisor's brain) ----------

def route_after_routing(state: RequestState) -> str:
    routing = state["routing"]
    assert routing is not None
    if routing.escalate:
        return "escalated"
    if routing.request_type in (RequestType.NEW_APPOINTMENT, RequestType.RESCHEDULE):
        return "appointment"
    return "done"


# ---------- graph ----------

def build_graph():
    graph = StateGraph(RequestState)
    graph.add_node("intake", intake_node)
    graph.add_node("routing", routing_node)
    graph.add_node("scheduling", scheduling_node)
    graph.add_node("confirm_draft", confirm_draft_node)
    graph.add_node("ack_draft", ack_draft_node)

    graph.set_entry_point("intake")
    graph.add_edge("intake", "routing")
    graph.add_conditional_edges(
        "routing",
        route_after_routing,
        {"escalated": "ack_draft", "appointment": "scheduling", "done": END},
    )
    graph.add_edge("scheduling", "confirm_draft")
    graph.add_edge("confirm_draft", END)
    graph.add_edge("ack_draft", END)
    return graph.compile()


_compiled = None


def _get_graph():
    global _compiled
    if _compiled is None:
        _compiled = build_graph()
    return _compiled


# ---------- public API ----------

def _to_request(state: RequestState) -> PatientRequest:
    """Build a PatientRequest object from the current state."""
    intake = state["intake"]
    routing = state["routing"]
    request = PatientRequest(
        id=state["request_id"],
        created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        patient_name=state["patient_name"],
        contact=state["contact"],
        raw_message=state["raw_message"],
    )
    if intake is not None:
        request.reason_summary = intake.reason_summary
        request.preferred_time = intake.preferred_time
    if routing is not None:
        request.request_type = routing.request_type
        request.urgency = routing.urgency
        request.queue = routing.queue
        request.escalate = routing.escalate
        request.escalate_reason = routing.escalate_reason
    return request


async def process_request(patient_name: str, contact: str, raw_message: str) -> PatientRequest:
    """Run the full multi-agent pipeline for one patient message.

    Returns the final PatientRequest (already scheduled if applicable).
    The follow-up draft, if any, is stored for staff approval.
    """
    state: RequestState = {
        "request_id": new_id(),
        "patient_name": patient_name,
        "contact": contact,
        "raw_message": raw_message,
        "intake": None,
        "routing": None,
        "booking": None,
        "followup_draft": None,
    }
    final = await _get_graph().ainvoke(state)

    request = _to_request(final)  # type: ignore[arg-type]
    if final["booking"]:
        request.status = Status.SCHEDULED
    elif request.escalate:
        request.status = Status.NEEDS_HUMAN
    else:
        request.status = Status.NEW

    if final["followup_draft"]:
        conn = get_connection()
        try:
            save_followup(conn, request.id, final["followup_draft"])
        finally:
            conn.close()

    return request
