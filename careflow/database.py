"""Data layer — SQLite tables for requests and the audit log.

The audit log is a first-class feature: every agent decision is recorded so a
human can always answer "why did the AI do that?" — that traceability is what
makes an agentic product trustworthy in a clinic setting.
"""

from __future__ import annotations

import sqlite3
import uuid
from datetime import datetime, timezone
from pathlib import Path

from .models import PatientRequest, Queue, RequestType, Status, Urgency

DB_PATH = Path("careflow.db")


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def new_id() -> str:
    return uuid.uuid4().hex[:8]


def get_connection(path: Path | str = DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(str(path))
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS requests (
            id              TEXT PRIMARY KEY,
            created_at      TEXT NOT NULL,
            patient_name    TEXT NOT NULL,
            contact         TEXT NOT NULL,
            raw_message     TEXT NOT NULL,
            reason_summary  TEXT NOT NULL DEFAULT '',
            preferred_time  TEXT,
            request_type    TEXT NOT NULL,
            urgency         TEXT NOT NULL,
            queue           TEXT NOT NULL,
            escalate        INTEGER NOT NULL DEFAULT 0,
            escalate_reason TEXT NOT NULL DEFAULT '',
            status          TEXT NOT NULL
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS audit_log (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            timestamp  TEXT NOT NULL,
            actor      TEXT NOT NULL,     -- which agent / human did it
            action     TEXT NOT NULL,
            detail     TEXT NOT NULL DEFAULT ''
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS slots (
            slot  TEXT PRIMARY KEY,       -- e.g. '2026-07-15 09:00'
            taken INTEGER NOT NULL DEFAULT 0
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS appointments (
            id         TEXT PRIMARY KEY,
            request_id TEXT NOT NULL UNIQUE,   -- UNIQUE = idempotency at the DB level
            slot       TEXT NOT NULL,
            patient    TEXT NOT NULL,
            created_at TEXT NOT NULL,
            note       TEXT NOT NULL DEFAULT ''
        )
        """
    )
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS followups (
            id         INTEGER PRIMARY KEY AUTOINCREMENT,
            request_id TEXT NOT NULL,
            draft      TEXT NOT NULL,
            approved   INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


# ---------- requests ----------

def save_request(conn: sqlite3.Connection, request: PatientRequest) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO requests
        (id, created_at, patient_name, contact, raw_message, reason_summary,
         preferred_time, request_type, urgency, queue, escalate, escalate_reason, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            request.id, request.created_at, request.patient_name, request.contact,
            request.raw_message, request.reason_summary, request.preferred_time,
            request.request_type.value, request.urgency.value, request.queue.value,
            int(request.escalate), request.escalate_reason, request.status.value,
        ),
    )
    conn.commit()


def load_requests(conn: sqlite3.Connection) -> list[PatientRequest]:
    rows = conn.execute(
        "SELECT id, created_at, patient_name, contact, raw_message, reason_summary,"
        " preferred_time, request_type, urgency, queue, escalate, escalate_reason, status"
        " FROM requests ORDER BY created_at DESC"
    ).fetchall()
    return [
        PatientRequest(
            id=r[0], created_at=r[1], patient_name=r[2], contact=r[3], raw_message=r[4],
            reason_summary=r[5], preferred_time=r[6], request_type=RequestType(r[7]),
            urgency=Urgency(r[8]), queue=Queue(r[9]), escalate=bool(r[10]),
            escalate_reason=r[11], status=Status(r[12]),
        )
        for r in rows
    ]


def update_status(conn: sqlite3.Connection, request_id: str, status: Status, actor: str) -> None:
    conn.execute("UPDATE requests SET status = ? WHERE id = ?", (status.value, request_id))
    conn.commit()
    log_action(conn, request_id, actor, "status_changed", f"-> {status.value}")


# ---------- audit ----------

def log_action(
    conn: sqlite3.Connection, request_id: str, actor: str, action: str, detail: str = ""
) -> None:
    conn.execute(
        "INSERT INTO audit_log (request_id, timestamp, actor, action, detail) VALUES (?, ?, ?, ?, ?)",
        (request_id, _now(), actor, action, detail),
    )
    conn.commit()


def load_audit(conn: sqlite3.Connection, request_id: str) -> list[dict]:
    rows = conn.execute(
        "SELECT timestamp, actor, action, detail FROM audit_log WHERE request_id = ? ORDER BY id",
        (request_id,),
    ).fetchall()
    return [{"timestamp": r[0], "actor": r[1], "action": r[2], "detail": r[3]} for r in rows]


# ---------- demo seed ----------

_SEED = [
    ("Maria Lopez", "maria@example.com",
     "Hi, I need to reschedule my cleaning from Thursday to sometime next week.",
     "Wants to move Thursday cleaning to next week", RequestType.RESCHEDULE,
     Urgency.ROUTINE, Queue.SCHEDULING, False, "", Status.NEW),
    ("James Carter", "james@example.com",
     "I was billed twice for my last visit, can someone check?",
     "Reports a possible double charge on last visit", RequestType.BILLING_QUESTION,
     Urgency.SOON, Queue.BILLING, False, "", Status.NEW),
    ("Anonymous", "0300-0000000",
     "My tooth broke last night and the pain is really bad, I need help today.",
     "Broken tooth with severe pain, wants same-day help", RequestType.NEW_APPOINTMENT,
     Urgency.URGENT, Queue.CLINICAL_STAFF, True,
     "Pain + possible injury mentioned — human review required", Status.NEEDS_HUMAN),
]


def seed_demo_data(conn: sqlite3.Connection) -> None:
    """Insert a few example requests (only if the table is empty)."""
    count = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    if not count:
        for name, contact, message, summary, rtype, urgency, queue, escalate, reason, status in _SEED:
            request = PatientRequest(
                id=new_id(), created_at=_now(), patient_name=name, contact=contact,
                raw_message=message, reason_summary=summary, request_type=rtype,
                urgency=urgency, queue=queue, escalate=escalate,
                escalate_reason=reason, status=status,
            )
            save_request(conn, request)
            log_action(conn, request.id, "seed", "created", "demo data")
    seed_slots(conn)


# ---------- slots & appointments (Scheduling Agent tools) ----------

def seed_slots(conn: sqlite3.Connection) -> None:
    """Generate bookable slots for the next 7 days (skips weekends)."""
    from datetime import timedelta

    count = conn.execute("SELECT COUNT(*) FROM slots").fetchone()[0]
    if count:
        return
    day = datetime.now(timezone.utc)
    added = 0
    while added < 25:
        day += timedelta(days=1)
        if day.weekday() >= 5:  # Sat/Sun
            continue
        for hour in ("09:00", "10:00", "11:00", "14:00", "15:00"):
            conn.execute(
                "INSERT OR IGNORE INTO slots (slot) VALUES (?)",
                (f"{day.strftime('%Y-%m-%d')} {hour}",),
            )
            added += 1
    conn.commit()


def available_slots(conn: sqlite3.Connection, limit: int = 15) -> list[str]:
    """TOOL: list open slots, earliest first."""
    rows = conn.execute(
        "SELECT slot FROM slots WHERE taken = 0 ORDER BY slot LIMIT ?", (limit,)
    ).fetchall()
    return [r[0] for r in rows]


def book_appointment(
    conn: sqlite3.Connection, request_id: str, slot: str, patient: str, note: str = ""
) -> dict:
    """TOOL: book a slot for a request — IDEMPOTENT.

    Calling this twice with the same request_id returns the existing booking
    instead of creating a second one. The UNIQUE constraint on request_id is
    the hard guarantee underneath the soft check.
    """
    existing = conn.execute(
        "SELECT id, slot FROM appointments WHERE request_id = ?", (request_id,)
    ).fetchone()
    if existing:
        return {"appointment_id": existing[0], "slot": existing[1], "already_booked": True}

    updated = conn.execute(
        "UPDATE slots SET taken = 1 WHERE slot = ? AND taken = 0", (slot,)
    ).rowcount
    if not updated:
        raise ValueError(f"Slot {slot} is no longer available")

    appointment_id = new_id()
    conn.execute(
        "INSERT INTO appointments (id, request_id, slot, patient, created_at, note)"
        " VALUES (?, ?, ?, ?, ?, ?)",
        (appointment_id, request_id, slot, patient, _now(), note),
    )
    conn.commit()
    return {"appointment_id": appointment_id, "slot": slot, "already_booked": False}


def appointment_for_request(conn: sqlite3.Connection, request_id: str) -> dict | None:
    row = conn.execute(
        "SELECT id, slot, patient, note FROM appointments WHERE request_id = ?", (request_id,)
    ).fetchone()
    if not row:
        return None
    return {"appointment_id": row[0], "slot": row[1], "patient": row[2], "note": row[3]}


# ---------- follow-ups ----------

def save_followup(conn: sqlite3.Connection, request_id: str, draft: str) -> None:
    conn.execute(
        "INSERT INTO followups (request_id, draft, created_at) VALUES (?, ?, ?)",
        (request_id, draft, _now()),
    )
    conn.commit()


def followups_for_request(conn: sqlite3.Connection, request_id: str) -> list[dict]:
    rows = conn.execute(
        "SELECT id, draft, approved, created_at FROM followups WHERE request_id = ? ORDER BY id",
        (request_id,),
    ).fetchall()
    return [{"id": r[0], "draft": r[1], "approved": bool(r[2]), "created_at": r[3]} for r in rows]


def approve_followup(conn: sqlite3.Connection, followup_id: int) -> None:
    conn.execute("UPDATE followups SET approved = 1 WHERE id = ?", (followup_id,))
    conn.commit()


# ---------- metrics (Insights Agent input — computed in CODE, not by the LLM) ----------

def compute_metrics(conn: sqlite3.Connection) -> dict:
    """Deterministic operational metrics. The Insights Agent only narrates
    these numbers — it never invents its own."""
    total = conn.execute("SELECT COUNT(*) FROM requests").fetchone()[0]
    by_type = dict(
        conn.execute("SELECT request_type, COUNT(*) FROM requests GROUP BY request_type").fetchall()
    )
    by_urgency = dict(
        conn.execute("SELECT urgency, COUNT(*) FROM requests GROUP BY urgency").fetchall()
    )
    by_status = dict(
        conn.execute("SELECT status, COUNT(*) FROM requests GROUP BY status").fetchall()
    )
    escalated = conn.execute("SELECT COUNT(*) FROM requests WHERE escalate = 1").fetchone()[0]
    booked = conn.execute("SELECT COUNT(*) FROM appointments").fetchone()[0]
    return {
        "total_requests": total,
        "by_type": by_type,
        "by_urgency": by_urgency,
        "by_status": by_status,
        "escalated": escalated,
        "escalation_rate_pct": round(escalated / total * 100, 1) if total else 0.0,
        "appointments_booked": booked,
    }
