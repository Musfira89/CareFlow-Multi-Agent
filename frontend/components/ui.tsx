// Small shared UI primitives — consistent badges, cards and metric tiles.

const URGENCY_STYLES: Record<string, string> = {
  routine: "bg-slate-100 text-slate-700",
  soon: "bg-amber-50 text-amber-700",
  urgent: "bg-orange-100 text-orange-700",
  emergency: "bg-red-100 text-red-700",
};

const STATUS_STYLES: Record<string, string> = {
  new: "bg-blue-50 text-blue-700",
  needs_human: "bg-red-50 text-red-700",
  scheduled: "bg-emerald-50 text-emerald-700",
  completed: "bg-slate-100 text-slate-500",
};

export function UrgencyBadge({ urgency }: { urgency: string }) {
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${URGENCY_STYLES[urgency] ?? "bg-slate-100 text-slate-700"}`}
    >
      {urgency}
    </span>
  );
}

export function StatusBadge({ status }: { status: string }) {
  return (
    <span
      className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-medium ${STATUS_STYLES[status] ?? "bg-slate-100 text-slate-700"}`}
    >
      {status.replace("_", " ")}
    </span>
  );
}

export function Card({
  title,
  children,
  className = "",
}: {
  title?: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div className={`rounded-xl border border-slate-200 bg-white p-5 shadow-sm ${className}`}>
      {title && <h3 className="mb-3 text-sm font-semibold text-slate-900">{title}</h3>}
      {children}
    </div>
  );
}

export function Metric({ label, value }: { label: string; value: string | number }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-sm">
      <p className="text-sm text-slate-500">{label}</p>
      <p className="mt-1 text-2xl font-semibold text-slate-900">{value}</p>
    </div>
  );
}

export function BarChart({ data }: { data: Record<string, number> }) {
  const entries = Object.entries(data);
  const max = Math.max(...entries.map(([, v]) => v), 1);
  return (
    <div className="space-y-2">
      {entries.map(([label, value]) => (
        <div key={label} className="flex items-center gap-3">
          <span className="w-36 shrink-0 truncate text-xs text-slate-600">
            {label.replace("_", " ")}
          </span>
          <div className="h-5 flex-1 overflow-hidden rounded bg-slate-100">
            <div
              className="h-full rounded bg-brand-500"
              style={{ width: `${(value / max) * 100}%` }}
            />
          </div>
          <span className="w-6 text-right text-xs font-medium text-slate-700">{value}</span>
        </div>
      ))}
    </div>
  );
}
