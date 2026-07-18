"use client";

// Front Desk view — the live request queue with statuses, approvals and audit.

import { useCallback, useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { PatientRequest, RequestDetail } from "@/lib/types";
import { Card, Metric, StatusBadge, UrgencyBadge } from "@/components/ui";

const STATUSES = ["new", "needs_human", "scheduled", "completed"];

export default function FrontDeskPage() {
  const [requests, setRequests] = useState<PatientRequest[]>([]);
  const [selected, setSelected] = useState<RequestDetail | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refresh = useCallback(async () => {
    try {
      setRequests(await api.listRequests());
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load queue");
    }
  }, []);

  useEffect(() => {
    refresh();
  }, [refresh]);

  async function open(id: string) {
    setSelected(await api.getRequest(id));
  }

  async function setStatus(status: string) {
    if (!selected) return;
    setBusy(true);
    await api.setStatus(selected.request.id, status);
    await refresh();
    await open(selected.request.id);
    setBusy(false);
  }

  async function approve(followupId: number) {
    if (!selected) return;
    setBusy(true);
    await api.approveFollowup(followupId);
    await open(selected.request.id);
    setBusy(false);
  }

  const open_ = requests.filter((r) => r.status !== "completed").length;
  const needsHuman = requests.filter((r) => r.status === "needs_human").length;
  const urgent = requests.filter(
    (r) => r.urgency === "urgent" || r.urgency === "emergency",
  ).length;

  return (
    <div className="mx-auto max-w-6xl">
      <h1 className="text-2xl font-semibold">Request queue</h1>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      <div className="mt-6 grid grid-cols-3 gap-4">
        <Metric label="Open requests" value={open_} />
        <Metric label="Needs human review" value={needsHuman} />
        <Metric label="Urgent or emergency" value={urgent} />
      </div>

      <Card className="mt-6">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b border-slate-200 text-xs uppercase tracking-wide text-slate-500">
              <th className="pb-2 pr-3">Patient</th>
              <th className="pb-2 pr-3">Summary</th>
              <th className="pb-2 pr-3">Type</th>
              <th className="pb-2 pr-3">Urgency</th>
              <th className="pb-2 pr-3">Status</th>
              <th className="pb-2">Escalated</th>
            </tr>
          </thead>
          <tbody>
            {requests.map((r) => (
              <tr
                key={r.id}
                onClick={() => open(r.id)}
                className={`cursor-pointer border-b border-slate-100 hover:bg-slate-50 ${
                  selected?.request.id === r.id ? "bg-brand-50" : ""
                }`}
              >
                <td className="py-2.5 pr-3 font-medium">{r.patient_name}</td>
                <td className="max-w-xs truncate py-2.5 pr-3 text-slate-600">
                  {r.reason_summary}
                </td>
                <td className="py-2.5 pr-3 text-slate-600">
                  {r.request_type.replace("_", " ")}
                </td>
                <td className="py-2.5 pr-3">
                  <UrgencyBadge urgency={r.urgency} />
                </td>
                <td className="py-2.5 pr-3">
                  <StatusBadge status={r.status} />
                </td>
                <td className="py-2.5">{r.escalate ? "yes" : ""}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </Card>

      {selected && (
        <Card className="mt-6" title={`Request ${selected.request.id}`}>
          <div className="space-y-4 text-sm">
            <p>
              <span className="font-medium">{selected.request.patient_name}</span>{" "}
              <span className="text-slate-500">({selected.request.contact})</span>
            </p>
            <p className="rounded-lg bg-slate-50 p-3 text-slate-700">
              {selected.request.raw_message}
            </p>

            {selected.request.escalate && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">
                Escalated: {selected.request.escalate_reason}
              </div>
            )}

            {selected.appointment && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-emerald-800">
                Appointment: <strong>{selected.appointment.slot}</strong>
                {selected.appointment.note && (
                  <span className="block text-xs">{selected.appointment.note}</span>
                )}
              </div>
            )}

            {selected.followups.map((f) => (
              <div key={f.id} className="rounded-lg border border-slate-200 p-3">
                <div className="mb-2 flex items-center justify-between">
                  <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                    Follow-up draft — {f.approved ? "approved and sent" : "awaiting approval"}
                  </p>
                  {!f.approved && (
                    <button
                      onClick={() => approve(f.id)}
                      disabled={busy}
                      className="rounded-lg bg-brand-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
                    >
                      Approve and send
                    </button>
                  )}
                </div>
                <p className="text-slate-700">{f.draft}</p>
              </div>
            ))}

            <div className="flex items-center gap-2">
              <span className="text-slate-500">Set status:</span>
              {STATUSES.map((s) => (
                <button
                  key={s}
                  onClick={() => setStatus(s)}
                  disabled={busy || selected.request.status === s}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                    selected.request.status === s
                      ? "border-brand-600 bg-brand-50 text-brand-700"
                      : "border-slate-300 text-slate-600 hover:bg-slate-50"
                  }`}
                >
                  {s.replace("_", " ")}
                </button>
              ))}
            </div>

            <details>
              <summary className="cursor-pointer text-xs font-semibold uppercase tracking-wide text-slate-500">
                Audit log — every decision, recorded
              </summary>
              <div className="mt-2 space-y-1">
                {selected.audit.map((entry, i) => (
                  <p key={i} className="text-xs text-slate-500">
                    {entry.timestamp} · {entry.actor} · {entry.action}
                    {entry.detail && ` · ${entry.detail}`}
                  </p>
                ))}
              </div>
            </details>
          </div>
        </Card>
      )}
    </div>
  );
}
