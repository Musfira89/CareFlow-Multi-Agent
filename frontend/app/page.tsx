"use client";

// Patient view — submit a request, watch the agent pipeline handle it.

import { useState } from "react";
import { api } from "@/lib/api";
import type { CreateResult } from "@/lib/types";
import { Card, StatusBadge, UrgencyBadge } from "@/components/ui";

export default function PatientPage() {
  const [name, setName] = useState("");
  const [contact, setContact] = useState("");
  const [message, setMessage] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [result, setResult] = useState<CreateResult | null>(null);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      setResult(await api.createRequest(name.trim(), contact.trim(), message.trim()));
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-2xl">
      <h1 className="text-2xl font-semibold">Contact the clinic</h1>
      <p className="mt-1 text-sm text-slate-500">
        Describe what you need — our team will take it from there.
      </p>

      <Card className="mt-6">
        <form onSubmit={submit} className="space-y-4">
          <div>
            <label className="mb-1 block text-sm font-medium">Your name</label>
            <input
              value={name}
              onChange={(e) => setName(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">Phone or email</label>
            <input
              value={contact}
              onChange={(e) => setContact(e.target.value)}
              required
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
            />
          </div>
          <div>
            <label className="mb-1 block text-sm font-medium">How can we help?</label>
            <textarea
              value={message}
              onChange={(e) => setMessage(e.target.value)}
              required
              rows={4}
              placeholder="e.g. I'd like to book a cleaning sometime next week, mornings are best."
              className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm focus:border-brand-500 focus:outline-none"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="w-full rounded-lg bg-brand-600 py-2.5 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
          >
            {loading ? "Processing your request..." : "Submit request"}
          </button>
        </form>
      </Card>

      {error && (
        <Card className="mt-4 border-red-200 bg-red-50">
          <p className="text-sm text-red-700">{error}</p>
        </Card>
      )}

      {result && (
        <Card className="mt-4" title="Request received">
          <div className="space-y-3 text-sm">
            <p>
              Your reference ID is{" "}
              <span className="font-mono font-semibold">{result.request.id}</span>
            </p>
            <div className="flex items-center gap-2">
              <UrgencyBadge urgency={result.request.urgency} />
              <StatusBadge status={result.request.status} />
            </div>

            {result.request.urgency === "emergency" && (
              <div className="rounded-lg border border-red-200 bg-red-50 p-3 text-red-800">
                Your message suggests this may be an emergency. Please call the
                clinic directly or your local emergency number right now — do
                not wait for an online response.
              </div>
            )}

            {result.appointment && (
              <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3 text-emerald-800">
                We&apos;ve reserved <strong>{result.appointment.slot}</strong> for
                you. You&apos;ll receive a confirmation once our staff reviews it.
              </div>
            )}

            {!result.appointment && result.request.escalate && (
              <div className="rounded-lg border border-blue-200 bg-blue-50 p-3 text-blue-800">
                A member of our staff will review your request personally and
                get back to you.
              </div>
            )}
          </div>
        </Card>
      )}
    </div>
  );
}
