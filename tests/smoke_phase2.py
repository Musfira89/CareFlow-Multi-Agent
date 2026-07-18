"""Phase 2 smoke test — scheduling (with idempotency proof) + insights.

Uses a TEMPORARY database so it never touches the app's data.
Run from the project root:  python tests/smoke_phase2.py
"""

import asyncio
import sys
import tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from careflow.agents.insights import write_weekly_summary  # noqa: E402
from careflow.agents.scheduling import run_scheduling  # noqa: E402
from careflow.database import (  # noqa: E402
    compute_metrics,
    get_connection,
    new_id,
    seed_demo_data,
    seed_slots,
)
from careflow.models import PatientRequest, RequestType, Urgency  # noqa: E402
from datetime import datetime, timezone  # noqa: E402


async def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        conn = get_connection(Path(tmp) / "test.db")
        seed_demo_data(conn)
        seed_slots(conn)

        request = PatientRequest(
            id=new_id(),
            created_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
            patient_name="Test Patient",
            contact="test@example.com",
            raw_message="I want a check-up next week, mornings please.",
            reason_summary="Wants a routine check-up next week, prefers mornings",
            preferred_time="next week, mornings",
            request_type=RequestType.NEW_APPOINTMENT,
            urgency=Urgency.ROUTINE,
        )

        # --- Scheduling + idempotency ---
        booking1 = await run_scheduling(conn, request)
        assert booking1 is not None, "No booking returned"
        print(f"Booked slot: {booking1['slot']}  (note: {booking1['note']})")
        assert not booking1["already_booked"]

        booking2 = await run_scheduling(conn, request)  # same request AGAIN
        assert booking2 is not None
        assert booking2["already_booked"], "Second call created a NEW booking — idempotency broken!"
        assert booking2["slot"] == booking1["slot"]
        print("Idempotency proven: second call returned the SAME booking, no double-book.")

        # --- Insights ---
        metrics = compute_metrics(conn)
        print(f"Metrics: total={metrics['total_requests']}, booked={metrics['appointments_booked']}, "
              f"escalation_rate={metrics['escalation_rate_pct']}%")
        summary = await write_weekly_summary(metrics)
        assert summary, "Insights agent returned empty summary"
        print(f"Weekly summary: {summary[:200]}...")

        conn.close()
    print("\nPHASE 2 SMOKE TEST PASSED")


if __name__ == "__main__":
    asyncio.run(main())
