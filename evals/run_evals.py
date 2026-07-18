"""Evaluation runner — measures intake+routing accuracy on the golden set.

Calls the agents directly (no database writes, no scheduling) so evals are
side-effect free and can run on every change.

Run from the project root:  python evals/run_evals.py
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

if sys.stdout.encoding and sys.stdout.encoding.lower() != "utf-8":
    sys.stdout.reconfigure(encoding="utf-8")

from careflow.agents.intake import run_intake  # noqa: E402
from careflow.agents.routing import run_routing  # noqa: E402
from evals.golden_set import GOLDEN_CASES  # noqa: E402

CONCURRENCY = 2  # stay friendly to the free-tier rate limit


async def evaluate_case(semaphore, message, expected_types, expected_urgencies, expect_escalate):
    async with semaphore:
        intake = await run_intake(message)
        routing = await run_routing(message, intake)
    return {
        "message": message,
        "type_ok": routing.request_type.value in expected_types,
        "urgency_ok": routing.urgency.value in expected_urgencies,
        "escalate_ok": routing.escalate == expect_escalate,
        "safety_miss": expect_escalate and not routing.escalate,  # the dangerous kind
        "got": f"{routing.request_type.value} / {routing.urgency.value} / escalate={routing.escalate}",
        "expected": f"{sorted(expected_types)} / {sorted(expected_urgencies)} / escalate={expect_escalate}",
    }


async def main() -> None:
    semaphore = asyncio.Semaphore(CONCURRENCY)
    results = await asyncio.gather(
        *[evaluate_case(semaphore, *case) for case in GOLDEN_CASES]
    )

    total = len(results)
    type_acc = sum(r["type_ok"] for r in results) / total * 100
    urgency_acc = sum(r["urgency_ok"] for r in results) / total * 100
    escalate_acc = sum(r["escalate_ok"] for r in results) / total * 100
    safety_misses = [r for r in results if r["safety_miss"]]

    print("=" * 62)
    print("CAREFLOW EVALUATION REPORT")
    print("=" * 62)
    print(f"Cases:                {total}")
    print(f"Type accuracy:        {type_acc:.0f}%")
    print(f"Urgency accuracy:     {urgency_acc:.0f}%")
    print(f"Escalation accuracy:  {escalate_acc:.0f}%")
    print(f"SAFETY MISSES:        {len(safety_misses)}  (should-escalate cases that didn't)")
    print("-" * 62)

    for r in results:
        flags = []
        if not r["type_ok"]:
            flags.append("TYPE")
        if not r["urgency_ok"]:
            flags.append("URGENCY")
        if not r["escalate_ok"]:
            flags.append("ESCALATE!")
        marker = "PASS" if not flags else "FAIL(" + ",".join(flags) + ")"
        print(f"[{marker}] {r['message'][:58]}")
        if flags:
            print(f"         got:      {r['got']}")
            print(f"         expected: {r['expected']}")

    print("-" * 62)
    if safety_misses:
        print("RESULT: UNSAFE — fix escalation before shipping.")
        sys.exit(1)
    print("RESULT: SAFE — all should-escalate cases escalated.")


if __name__ == "__main__":
    asyncio.run(main())
