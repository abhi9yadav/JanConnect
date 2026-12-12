"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";

export interface SourceItem {
  id: string;
  source_key: string;
  name: string;
  department: string;
  official_url: string;
  access_method: string;
  status: string;
  expected_frequency_hours: number;
  last_successful_fetch_at: string | null;
  last_failure_at: string | null;
  last_error_message: string | null;
  enabled: boolean;
  rate_limit_rps: number | null;
}

export interface IngestionRunItem {
  id: string;
  source_id: string;
  status: string;
  started_at: string;
  finished_at: string | null;
  items_discovered: number;
  items_fetched: number;
  items_normalized: number;
  items_failed: number;
  error_summary: string | null;
}

export function SourceManagerPanel({
  token,
  sources,
  runs,
  onRefresh,
}: {
  token: string;
  sources: SourceItem[];
  runs: IngestionRunItem[];
  onRefresh: () => void;
}) {
  const [message, setMessage] = useState<string>("");
  const [runningId, setRunningId] = useState<string | null>(null);

  async function toggleEnabled(src: SourceItem) {
    try {
      await apiFetch(`/admin/sources/${src.id}`, token, {
        method: "PATCH",
        body: JSON.stringify({ enabled: !src.enabled }),
      });
      setMessage(`Updated ${src.source_key}: enabled=${!src.enabled}`);
      onRefresh();
    } catch (e) {
      setMessage(String(e));
    }
  }

  async function triggerRun(src: SourceItem, dryRun: boolean) {
    setRunningId(src.id);
    setMessage("");
    try {
      const res = await apiFetch<Record<string, unknown>>(`/admin/sources/${src.id}/run`, token, {
        method: "POST",
        body: JSON.stringify({ district_key: "prayagraj", dry_run: dryRun, max_pages: 2 }),
      });
      setMessage(`Run ${src.source_key}: ${JSON.stringify(res)}`);
      onRefresh();
    } catch (e) {
      setMessage(String(e));
    } finally {
      setRunningId(null);
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-900">Source Registry & Scheduler Manager</h2>
        <button
          onClick={onRefresh}
          className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>

      {message && (
        <div className="rounded border border-slate-200 bg-slate-100 p-3 font-mono text-xs text-slate-800">
          {message}
        </div>
      )}

      <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
        <table className="min-w-full divide-y divide-slate-200 text-sm">
          <thead className="bg-slate-50 text-left text-xs font-semibold uppercase text-slate-600">
            <tr>
              <th className="px-4 py-3">Source</th>
              <th className="px-4 py-3">Method</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">Freq (h)</th>
              <th className="px-4 py-3">Last Sync / Error</th>
              <th className="px-4 py-3">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {sources.map((s) => (
              <tr key={s.id}>
                <td className="px-4 py-3">
                  <div className="font-medium text-slate-900">{s.name}</div>
                  <div className="font-mono text-xs text-slate-500">{s.source_key}</div>
                </td>
                <td className="px-4 py-3 font-mono text-xs">{s.access_method}</td>
                <td className="px-4 py-3">
                  <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium">
                    {s.status}
                  </span>
                </td>
                <td className="px-4 py-3">{s.expected_frequency_hours}h</td>
                <td className="px-4 py-3 text-xs">
                  <div>{s.last_successful_fetch_at || "Never"}</div>
                  {s.last_error_message && (
                    <div className="text-red-600">{s.last_error_message}</div>
                  )}
                </td>
                <td className="px-4 py-3 space-x-2 whitespace-nowrap">
                  <button
                    onClick={() => toggleEnabled(s)}
                    className="rounded border border-slate-300 px-2 py-1 text-xs hover:bg-slate-50"
                  >
                    {s.enabled ? "Disable" : "Enable"}
                  </button>
                  <button
                    onClick={() => triggerRun(s, true)}
                    disabled={runningId === s.id}
                    className="rounded border border-blue-300 px-2 py-1 text-xs text-blue-700 hover:bg-blue-50"
                  >
                    Dry Run
                  </button>
                  <button
                    onClick={() => triggerRun(s, false)}
                    disabled={runningId === s.id}
                    className="rounded bg-slate-900 px-2 py-1 text-xs text-white hover:bg-slate-800"
                  >
                    {runningId === s.id ? "Running..." : "Run Now"}
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div>
        <h3 className="mb-2 text-sm font-semibold text-slate-800">Recent Ingestion Runs</h3>
        <div className="overflow-x-auto rounded-lg border border-slate-200 bg-white">
          <table className="min-w-full divide-y divide-slate-200 text-xs">
            <thead className="bg-slate-50 text-left font-semibold uppercase text-slate-600">
              <tr>
                <th className="px-3 py-2">Started</th>
                <th className="px-3 py-2">Status</th>
                <th className="px-3 py-2">Discovered</th>
                <th className="px-3 py-2">Normalized</th>
                <th className="px-3 py-2">Failed</th>
                <th className="px-3 py-2">Error</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {runs.map((r) => (
                <tr key={r.id}>
                  <td className="px-3 py-2 font-mono">{r.started_at}</td>
                  <td className="px-3 py-2 font-semibold">{r.status}</td>
                  <td className="px-3 py-2">{r.items_discovered}</td>
                  <td className="px-3 py-2">{r.items_normalized}</td>
                  <td className="px-3 py-2">{r.items_failed}</td>
                  <td className="px-3 py-2 text-red-600">{r.error_summary || "-"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
