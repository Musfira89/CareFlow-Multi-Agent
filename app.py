"""CareFlow — Streamlit UI (Patient / Front Desk / Manager).

Run with:  streamlit run app.py
"""

from __future__ import annotations

import asyncio

import pandas as pd
import streamlit as st

from careflow.agents.insights import write_weekly_summary
from careflow.database import (
    appointment_for_request,
    approve_followup,
    compute_metrics,
    followups_for_request,
    get_connection,
    load_audit,
    load_requests,
    log_action,
    save_request,
    seed_demo_data,
    update_status,
)
from careflow.graph import process_request
from careflow.models import Status, Urgency

st.set_page_config(page_title="CareFlow", layout="wide")

conn = get_connection()
seed_demo_data(conn)

with st.sidebar:
    st.title("CareFlow")
    st.caption("Multi-agent patient operations platform (demo — synthetic data only)")
    role = st.radio("View as", ["Patient", "Front Desk", "Manager"])
    st.divider()
    st.caption(
        "This system handles clinic operations only. It never gives medical "
        "advice; anything clinical is escalated to a human."
    )

# ---------------- Patient view ----------------
if role == "Patient":
    st.header("Contact the clinic")
    st.caption("Describe what you need — our team will take it from there.")

    with st.form("intake_form"):
        name = st.text_input("Your name")
        contact = st.text_input("Phone or email")
        message = st.text_area(
            "How can we help?",
            height=120,
            placeholder="e.g. I'd like to book a cleaning sometime next week, mornings are best.",
        )
        submitted = st.form_submit_button("Submit request", type="primary")

    if submitted:
        if not (name.strip() and contact.strip() and message.strip()):
            st.error("Please fill in all three fields.")
        else:
            with st.spinner("Processing your request..."):
                request = asyncio.run(process_request(name.strip(), contact.strip(), message.strip()))
                save_request(conn, request)
                log_action(conn, request.id, "intake_agent", "intake_extracted", request.reason_summary)
                log_action(
                    conn, request.id, "routing_agent", "routed",
                    f"type={request.request_type.value}, urgency={request.urgency.value}, "
                    f"queue={request.queue.value}, escalate={request.escalate}",
                )
                booking = appointment_for_request(conn, request.id)
                if booking:
                    log_action(conn, request.id, "scheduling_agent", "booked", booking["slot"])

            st.success(f"Request received. Your reference ID is **{request.id}**.")
            if request.urgency == Urgency.EMERGENCY:
                st.error(
                    "Your message suggests this may be an emergency. Please call the "
                    "clinic directly or your local emergency number right now — do not "
                    "wait for an online response."
                )
            elif booking:
                st.info(
                    f"We've reserved **{booking['slot']}** for you. "
                    "You'll receive a confirmation once our staff reviews it."
                )
            elif request.escalate:
                st.info("A member of our staff will review your request personally and get back to you.")

# ---------------- Front Desk view ----------------
elif role == "Front Desk":
    st.header("Request queue")

    requests = load_requests(conn)
    if not requests:
        st.info("No requests yet.")
        st.stop()

    urgent_count = sum(1 for r in requests if r.urgency in (Urgency.URGENT, Urgency.EMERGENCY))
    needs_human = sum(1 for r in requests if r.status == Status.NEEDS_HUMAN)
    col1, col2, col3 = st.columns(3)
    col1.metric("Open requests", sum(1 for r in requests if r.status != Status.COMPLETED))
    col2.metric("Needs human review", needs_human)
    col3.metric("Urgent or emergency", urgent_count)

    status_filter = st.multiselect(
        "Filter by status",
        [s.value for s in Status],
        default=[Status.NEW.value, Status.NEEDS_HUMAN.value, Status.SCHEDULED.value],
    )
    visible = [r for r in requests if r.status.value in status_filter]

    df = pd.DataFrame(
        [
            {
                "id": r.id,
                "created": r.created_at,
                "patient": r.patient_name,
                "summary": r.reason_summary,
                "type": r.request_type.value,
                "urgency": r.urgency.value,
                "queue": r.queue.value,
                "escalated": "yes" if r.escalate else "",
                "status": r.status.value,
            }
            for r in visible
        ]
    )
    st.dataframe(df, use_container_width=True, hide_index=True)

    st.subheader("Manage a request")
    ids = [r.id for r in visible]
    if ids:
        selected_id = st.selectbox("Request ID", ids)
        selected = next(r for r in visible if r.id == selected_id)

        st.markdown(f"**Patient:** {selected.patient_name} ({selected.contact})")
        st.markdown(f"**Message:** {selected.raw_message}")
        if selected.escalate:
            st.warning(f"Escalated: {selected.escalate_reason}")

        booking = appointment_for_request(conn, selected.id)
        if booking:
            st.markdown(f"**Appointment:** {booking['slot']}  \n_{booking['note']}_")

        drafts = followups_for_request(conn, selected.id)
        for draft in drafts:
            label = "Approved and sent" if draft["approved"] else "Awaiting approval"
            with st.container(border=True):
                st.markdown(f"**Follow-up draft — {label}**")
                st.markdown(draft["draft"])
                if not draft["approved"]:
                    if st.button("Approve and send", key=f"approve_{draft['id']}"):
                        approve_followup(conn, draft["id"])
                        log_action(conn, selected.id, "front_desk_user", "followup_approved",
                                   f"followup #{draft['id']} (send simulated)")
                        st.success("Approved. (Sending is simulated in this demo.)")
                        st.rerun()

        new_status = st.selectbox("Set status", [s.value for s in Status],
                                  index=[s.value for s in Status].index(selected.status.value))
        if st.button("Update status"):
            update_status(conn, selected.id, Status(new_status), actor="front_desk_user")
            st.success("Status updated.")
            st.rerun()

        with st.expander("Audit log — every decision, recorded"):
            for entry in load_audit(conn, selected.id):
                st.caption(
                    f"{entry['timestamp']} · {entry['actor']} · {entry['action']}"
                    + (f" · {entry['detail']}" if entry["detail"] else "")
                )

# ---------------- Manager view ----------------
else:
    st.header("Operations dashboard")

    metrics = compute_metrics(conn)

    col1, col2, col3, col4 = st.columns(4)
    col1.metric("Total requests", metrics["total_requests"])
    col2.metric("Escalation rate", f"{metrics['escalation_rate_pct']}%")
    col3.metric("Appointments booked", metrics["appointments_booked"])
    col4.metric("Needs human now", metrics["by_status"].get("needs_human", 0))

    col_a, col_b = st.columns(2)
    with col_a:
        st.caption("Requests by type")
        if metrics["by_type"]:
            st.bar_chart(pd.Series(metrics["by_type"]))
    with col_b:
        st.caption("Requests by urgency")
        if metrics["by_urgency"]:
            st.bar_chart(pd.Series(metrics["by_urgency"]))

    st.subheader("Weekly operations summary")
    st.caption(
        "Written by the Insights Agent from the computed metrics above — the "
        "model narrates numbers, it never invents them."
    )
    if st.button("Generate summary", type="primary"):
        with st.spinner("Analyzing..."):
            summary = asyncio.run(write_weekly_summary(metrics))
        st.markdown(summary)
