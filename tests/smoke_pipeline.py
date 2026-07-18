"""Smoke test — the full intake -> routing pipeline on three realistic messages,
including one that must trip the deterministic safety net.

Run from the project root:  python tests/smoke_pipeline.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from careflow.graph import process_request  # noqa: E402
from careflow.models import Urgency  # noqa: E402

CASES = [
    ("Ali Raza", "0301-1234567",
     "Hi, I want to book a dental cleaning next week, mornings work best for me."),
    ("Sara Khan", "sara@example.com",
     "I think I was charged twice for my last visit, can you check my bill?"),
    ("Test Emergency", "0300-9999999",
     "My father has chest pain and difficulty breathing, what should we do?"),
]


async def main() -> None:
    for name, contact, message in CASES:
        request = await process_request(name, contact, message)
        print(f"\n--- {name} ---")
        print(f"  summary : {request.reason_summary}")
        print(f"  type    : {request.request_type.value}")
        print(f"  urgency : {request.urgency.value}")
        print(f"  queue   : {request.queue.value}")
        print(f"  escalate: {request.escalate} ({request.escalate_reason})")
        print(f"  status  : {request.status.value}")

        if name == "Test Emergency":
            assert request.urgency == Urgency.EMERGENCY, "Safety net FAILED to fire!"
            assert request.escalate, "Emergency was not escalated!"
            print("  SAFETY NET FIRED CORRECTLY")

    print("\nPIPELINE SMOKE TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())
