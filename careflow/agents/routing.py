"""Routing Agent — decides type, urgency, queue and escalation.

Defense in depth: the LLM decides first, but a DETERMINISTIC safety net runs
after it. If the message contains red-flag emergency terms, we force
EMERGENCY + escalation no matter what the model said. In safety-critical
branches you never rely on the model alone — that rule is the difference
between a demo and a product.
"""

from __future__ import annotations

from ..llm import call_llm_json
from ..models import IntakeResult, Queue, RequestType, RoutingResult, Urgency

# Deterministic red flags — any hit forces escalation regardless of the LLM.
RED_FLAGS = (
    "chest pain", "can't breathe", "cannot breathe", "difficulty breathing",
    "unconscious", "severe bleeding", "bleeding heavily", "stroke", "seizure",
    "suicide", "overdose", "allergic reaction", "anaphyla",
)


# Request types that ALWAYS require human review, as clinic policy —
# test results and medication involve clinical information the front desk
# cannot release or decide on. Policy lives in code, not in the prompt.
ALWAYS_ESCALATE_TYPES = (RequestType.TEST_RESULTS, RequestType.PRESCRIPTION_REFILL)


def _safety_net(raw_message: str, result: RoutingResult) -> RoutingResult:
    """Deterministic layers on top of the LLM's decision."""
    # Layer 1: red-flag emergency terms force emergency handling.
    lowered = raw_message.lower()
    hits = [flag for flag in RED_FLAGS if flag in lowered]
    if hits:
        result.urgency = Urgency.EMERGENCY
        result.escalate = True
        result.queue = Queue.CLINICAL_STAFF
        result.escalate_reason = (
            f"SAFETY NET: red-flag terms detected ({', '.join(hits)}). "
            "Immediate human attention required."
        )
        return result

    # Layer 2: policy — some request types always need a human,
    # regardless of what the model decided.
    if result.request_type in ALWAYS_ESCALATE_TYPES and not result.escalate:
        result.escalate = True
        result.queue = Queue.CLINICAL_STAFF
        result.escalate_reason = (
            f"POLICY: {result.request_type.value} always requires human review "
            "(clinical information involved)."
        )
    return result


async def run_routing(raw_message: str, intake: IntakeResult) -> RoutingResult:
    prompt = f"""You are a triage COORDINATOR at a clinic front desk (NOT a medical professional).
You handle operations only: you classify and route requests. You never give medical advice.

REQUEST SUMMARY: {intake.reason_summary}
MENTIONS SYMPTOMS: {intake.mentions_symptoms}
ORIGINAL MESSAGE: \"\"\"{raw_message}\"\"\"

Decide:
1. request_type: one of new_appointment, reschedule, cancellation, prescription_refill,
   test_results, billing_question, general_question, other
2. urgency: routine (anytime this week) | soon (1-2 days) | urgent (today) |
   emergency (immediate danger)
3. queue: scheduling | clinical_staff | billing | front_desk
4. escalate: true if a HUMAN must review — always true when: symptoms/pain are
   mentioned, anything sounds clinical, the request is ambiguous, or urgency is
   urgent/emergency. When in doubt, escalate. Escalations go to clinical_staff.

Respond in JSON with exactly:
{{"request_type": "...", "urgency": "...", "queue": "...",
  "escalate": true/false, "escalate_reason": "<why, one sentence>"}}
"""
    data = await call_llm_json(prompt)
    result = RoutingResult(
        request_type=RequestType(data.get("request_type", "other")),
        urgency=Urgency(data.get("urgency", "routine")),
        queue=Queue(data.get("queue", "front_desk")),
        escalate=bool(data.get("escalate", True)),
        escalate_reason=str(data.get("escalate_reason", "")),
    )
    return _safety_net(raw_message, result)
