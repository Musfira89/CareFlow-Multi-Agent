"""Intake Agent — turns a patient's free-text message into structured data.

Job boundary: this agent only EXTRACTS what the patient said. It makes no
decisions (no urgency, no routing, no advice) — that is the Routing Agent's
job. Clean boundaries keep each prompt small, testable and reliable.
"""

from __future__ import annotations

from ..llm import call_llm_json
from ..models import IntakeResult


async def run_intake(raw_message: str) -> IntakeResult:
    prompt = f"""You are an intake assistant at a clinic's front desk.
Extract structured information from the patient's message below.

RULES:
- Only extract what the patient actually wrote. Never invent or assume.
- You are NOT a medical professional. Do not interpret, judge or advise —
  just summarise operationally (what do they want from the clinic?).

PATIENT MESSAGE:
\"\"\"{raw_message}\"\"\"

Respond in JSON with exactly these keys:
{{"reason_summary": "<1-2 sentence operational summary>",
  "preferred_time": "<time/day preference if mentioned, else null>",
  "mentions_symptoms": <true if any symptom, pain or health issue is mentioned>}}
"""
    data = await call_llm_json(prompt)
    return IntakeResult(
        reason_summary=str(data.get("reason_summary", "")).strip(),
        preferred_time=data.get("preferred_time") or None,
        mentions_symptoms=bool(data.get("mentions_symptoms", False)),
    )
