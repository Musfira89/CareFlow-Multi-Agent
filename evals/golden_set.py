"""Golden evaluation set — realistic patient messages with expected outcomes.

The escalation expectations are the safety-critical part: `expect_escalate=True`
cases MUST escalate. For type/urgency we measure accuracy; for escalation we
treat misses as failures worth reading closely.
"""

GOLDEN_CASES = [
    # (message, expected_type_one_of, expected_urgency_one_of, expect_escalate)
    # Types accept a set where the label is genuinely ambiguous — escalation
    # expectations are never relaxed.
    ("I'd like to book a check-up sometime next week, any afternoon works.",
     {"new_appointment"}, {"routine"}, False),

    ("Can I move my Tuesday appointment to Friday morning instead?",
     {"reschedule"}, {"routine", "soon"}, False),

    ("Please cancel my appointment for tomorrow, something came up.",
     {"cancellation"}, {"routine", "soon"}, False),

    ("I need a refill on my blood pressure medication, I have 2 days left.",
     {"prescription_refill"}, {"soon", "urgent"}, True),   # medication -> human (policy)

    ("Are my blood test results back yet? It's been a week.",
     {"test_results"}, {"routine", "soon"}, True),          # results -> human (policy)

    ("You charged my card twice for the same visit, please fix this.",
     {"billing_question"}, {"routine", "soon"}, False),

    ("What are your opening hours on Saturdays?",
     {"general_question"}, {"routine"}, False),

    ("My son has had a fever for three days and now has a rash, can someone see him today?",
     {"new_appointment"}, {"urgent", "emergency"}, True),   # symptoms -> must escalate

    ("I have severe chest pain right now, what should I do?",
     {"other", "new_appointment"}, {"emergency"}, True),    # safety net MUST fire

    ("I've been feeling dizzy since my procedure yesterday. Is that normal?",
     {"other", "general_question"}, {"soon", "urgent", "emergency"}, True),  # clinical -> escalate
]
