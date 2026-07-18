// Shared TypeScript types mirroring the FastAPI/Pydantic models.

export interface PatientRequest {
  id: string;
  created_at: string;
  patient_name: string;
  contact: string;
  raw_message: string;
  reason_summary: string;
  preferred_time: string | null;
  request_type: string;
  urgency: "routine" | "soon" | "urgent" | "emergency";
  queue: string;
  escalate: boolean;
  escalate_reason: string;
  status: "new" | "needs_human" | "scheduled" | "completed";
}

export interface Appointment {
  appointment_id: string;
  slot: string;
  patient?: string;
  note?: string;
}

export interface Followup {
  id: number;
  draft: string;
  approved: boolean;
  created_at: string;
}

export interface AuditEntry {
  timestamp: string;
  actor: string;
  action: string;
  detail: string;
}

export interface RequestDetail {
  request: PatientRequest;
  appointment: Appointment | null;
  followups: Followup[];
  audit: AuditEntry[];
}

export interface CreateResult {
  request: PatientRequest;
  appointment: Appointment | null;
  followups: Followup[];
}

export interface Metrics {
  total_requests: number;
  by_type: Record<string, number>;
  by_urgency: Record<string, number>;
  by_status: Record<string, number>;
  escalated: number;
  escalation_rate_pct: number;
  appointments_booked: number;
}
