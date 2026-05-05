import type { RunResult, Snapshot } from "./types";

const BASE_URL =
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://127.0.0.1:8000";

async function fetchJSON<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${BASE_URL}${path}`, {
    ...init,
    headers: { "Content-Type": "application/json", ...(init?.headers || {}) },
    cache: "no-store",
  });
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`API ${path} ${res.status}: ${text || res.statusText}`);
  }
  return res.json() as Promise<T>;
}

export function getSnapshot(): Promise<Snapshot> {
  return fetchJSON<Snapshot>("/api/snapshot");
}

export function runScan(opts?: {
  mode?: "dry-run" | "live";
  threshold?: number;
  lookback_days?: number;
}): Promise<RunResult> {
  return fetchJSON<RunResult>("/api/run", {
    method: "POST",
    body: JSON.stringify({
      mode: opts?.mode ?? "dry-run",
      source: "demo",
      policy_overrides: {
        idle_cpu_threshold: opts?.threshold ?? 5.0,
        lookback_days: opts?.lookback_days ?? 7,
      },
    }),
  });
}
