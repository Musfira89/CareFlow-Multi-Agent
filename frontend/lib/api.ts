// Thin client for the CareFlow FastAPI backend.

import type { CreateResult, Metrics, PatientRequest, RequestDetail } from "./types";

const API_BASE = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...init?.headers },
    cache: "no-store",
  });
  if (!response.ok) {
    const text = await response.text();
    throw new Error(`API ${response.status}: ${text}`);
  }
  return response.json() as Promise<T>;
}

export const api = {
  createRequest: (patient_name: string, contact: string, message: string) =>
    request<CreateResult>("/api/requests", {
      method: "POST",
      body: JSON.stringify({ patient_name, contact, message }),
    }),

  listRequests: () => request<PatientRequest[]>("/api/requests"),

  getRequest: (id: string) => request<RequestDetail>(`/api/requests/${id}`),

  setStatus: (id: string, status: string) =>
    request<{ ok: boolean }>(`/api/requests/${id}/status`, {
      method: "POST",
      body: JSON.stringify({ status }),
    }),

  approveFollowup: (id: number) =>
    request<{ ok: boolean }>(`/api/followups/${id}/approve`, { method: "POST" }),

  metrics: () => request<Metrics>("/api/metrics"),

  insightsSummary: () =>
    request<{ summary: string; metrics: Metrics }>("/api/insights/summary", {
      method: "POST",
    }),
};
