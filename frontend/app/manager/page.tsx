"use client";

// Manager view — operations dashboard driven by computed metrics,
// narrated by the Insights Agent.

import { useEffect, useState } from "react";
import { api } from "@/lib/api";
import type { Metrics } from "@/lib/types";
import { BarChart, Card, Metric } from "@/components/ui";

export default function ManagerPage() {
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [summary, setSummary] = useState<string | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    api
      .metrics()
      .then(setMetrics)
      .catch((err) =>
        setError(err instanceof Error ? err.message : "Failed to load metrics"),
      );
  }, []);

  async function generate() {
    setLoading(true);
    setError(null);
    try {
      const result = await api.insightsSummary();
      setSummary(result.summary);
      setMetrics(result.metrics);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to generate summary");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="mx-auto max-w-5xl">
      <h1 className="text-2xl font-semibold">Operations dashboard</h1>

      {error && <p className="mt-3 text-sm text-red-600">{error}</p>}

      {metrics && (
        <>
          <div className="mt-6 grid grid-cols-4 gap-4">
            <Metric label="Total requests" value={metrics.total_requests} />
            <Metric label="Escalation rate" value={`${metrics.escalation_rate_pct}%`} />
            <Metric label="Appointments booked" value={metrics.appointments_booked} />
            <Metric label="Needs human now" value={metrics.by_status["needs_human"] ?? 0} />
          </div>

          <div className="mt-6 grid grid-cols-2 gap-4">
            <Card title="Requests by type">
              <BarChart data={metrics.by_type} />
            </Card>
            <Card title="Requests by urgency">
              <BarChart data={metrics.by_urgency} />
            </Card>
          </div>
        </>
      )}

      <Card className="mt-6" title="Weekly operations summary">
        <p className="mb-3 text-xs text-slate-500">
          Written by the Insights Agent from the computed metrics above — the
          model narrates numbers, it never invents them.
        </p>
        <button
          onClick={generate}
          disabled={loading}
          className="rounded-lg bg-brand-600 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-700 disabled:opacity-60"
        >
          {loading ? "Analyzing..." : "Generate summary"}
        </button>
        {summary && (
          <p className="mt-4 rounded-lg bg-slate-50 p-4 text-sm leading-relaxed text-slate-700">
            {summary}
          </p>
        )}
      </Card>
    </div>
  );
}
