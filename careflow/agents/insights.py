"""Insights Agent — narrates operational metrics for the clinic manager.

Anti-hallucination split: the NUMBERS are computed deterministically in SQL
(database.compute_metrics); the LLM only turns those numbers into a readable
summary. An analytics agent that computes its own numbers will eventually lie
— one that narrates computed numbers cannot.
"""

from __future__ import annotations

import json

from ..llm import call_llm_json


async def write_weekly_summary(metrics: dict) -> str:
    prompt = f"""You are an operations analyst writing a brief weekly summary for a clinic manager.

Here are this period's COMPUTED metrics (the only numbers you may use — never
invent or extrapolate any other figure):

{json.dumps(metrics, indent=2)}

Write 4-6 sentences: overall volume, what dominates the workload, escalation
picture, booking activity, and one practical operational observation. Plain
business language, no medical commentary.

Respond in JSON with exactly: {{"summary": "<the summary>"}}
"""
    data = await call_llm_json(prompt, temperature=0.3)
    return str(data.get("summary", "")).strip()
