"""Typed data models — the shapes that flow between agents.

Design note: the Intake Agent and Routing Agent have SEPARATE outputs on
purpose. Intake extracts WHAT the patient said (no judgement); Routing DECIDES
what to do about it (type, urgency, queue, escalation). One agent, one job —
that separation is what makes a multi-agent system debuggable.
"""

from __future__ import annotations

from enum import Enum

from pydantic import BaseModel, Field


class RequestType(str, Enum):
    NEW_APPOINTMENT = "new_appointment"
    RESCHEDULE = "reschedule"
    CANCELLATION = "cancellation"
    PRESCRIPTION_REFILL = "prescription_refill"
    TEST_RESULTS = "test_results"
    BILLING_QUESTION = "billing_question"
    GENERAL_QUESTION = "general_question"
    OTHER = "other"


class Urgency(str, Enum):
    ROUTINE = "routine"        # anytime this week is fine
    SOON = "soon"              # within 1-2 days
    URGENT = "urgent"          # today
    EMERGENCY = "emergency"    # immediate — always escalated


class Status(str, Enum):
    NEW = "new"
    NEEDS_HUMAN = "needs_human"
    SCHEDULED = "scheduled"
    COMPLETED = "completed"


class Queue(str, Enum):
    SCHEDULING = "scheduling"
    CLINICAL_STAFF = "clinical_staff"   # escalations land here
    BILLING = "billing"
    FRONT_DESK = "front_desk"


class IntakeResult(BaseModel):
    """What the Intake Agent extracted from the patient's message."""

    reason_summary: str = Field(..., description="1-2 sentence operational summary")
    preferred_time: str | None = Field(None, description="e.g. 'tomorrow morning', if mentioned")
    mentions_symptoms: bool = Field(False, description="did the message mention any symptom?")


class RoutingResult(BaseModel):
    """What the Routing Agent decided."""

    request_type: RequestType
    urgency: Urgency
    queue: Queue
    escalate: bool = Field(..., description="must a human review this?")
    escalate_reason: str = Field("", description="why escalation was (not) needed")


class PatientRequest(BaseModel):
    """One request, end to end — stored in the database and shown in the queue."""

    id: str
    created_at: str
    patient_name: str
    contact: str
    raw_message: str

    # Filled by the agents
    reason_summary: str = ""
    preferred_time: str | None = None
    request_type: RequestType = RequestType.OTHER
    urgency: Urgency = Urgency.ROUTINE
    queue: Queue = Queue.FRONT_DESK
    escalate: bool = False
    escalate_reason: str = ""

    status: Status = Status.NEW
