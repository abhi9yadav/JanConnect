"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";

export function DataExplorerPanel({ token }: { token: string }) {
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Record<string, Array<Record<string, unknown>>> | null>(
    null
  );
  const [history, setHistory] = useState<Record<string, unknown> | null>(null);

  async function runSearch(e: React.FormEvent) {
    e.preventDefault();
    if (!query.trim()) return;
    const data = await apiFetch<Record<string, Array<Record<string, unknown>>>>(
      `/search?q=${encodeURIComponent(query)}`,
      token
    );
    setResults(data);
  }

  async function inspectHistory(targetType: string, id: string) {
    const h = await apiFetch<Record<string, unknown>>(
      `/admin/records/${targetType}/${id}/history`,
      token
    );
    setHistory(h);
  }

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-slate-900">Published Gold Data Explorer</h2>
      <form onSubmit={runSearch} className="flex gap-2">
        <input
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          placeholder="Search projects, notices, tenders, schemes, or Prayagraj locations..."
          className="flex-1 rounded border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <button
          type="submit"
          className="rounded bg-slate-900 px-4 py-2 text-sm font-medium text-white hover:bg-slate-800"
        >
          Search
        </button>
      </form>

      {results && (
        <div className="grid gap-4 md:grid-cols-2">
          {(["projects", "notices", "tenders", "schemes"] as const).map((bucket) => (
            <div key={bucket} className="rounded-lg border border-slate-200 bg-white p-4">
              <h3 className="text-sm font-semibold uppercase text-slate-700">
                {bucket} ({results[bucket]?.length || 0})
              </h3>
              <ul className="mt-2 space-y-2 text-sm">
                {(results[bucket] || []).map((item) => {
                  const typeMap = {
                    projects: "DEVELOPMENT_PROJECT",
                    notices: "GOVERNMENT_NOTICE",
                    tenders: "TENDER",
                    schemes: "GOVERNMENT_SCHEME",
                  };
                  return (
                    <li key={String(item.id)} className="border-b border-slate-100 pb-2">
                      <div className="font-medium text-slate-900">
                        {String(item.project_name || item.title || item.name)}
                      </div>
                      <button
                        onClick={() => inspectHistory(typeMap[bucket], String(item.id))}
                        className="mt-1 text-xs text-blue-700 underline"
                      >
                        View Version & Audit History
                      </button>
                    </li>
                  );
                })}
              </ul>
            </div>
          ))}
        </div>
      )}

      {history && (
        <div className="rounded-lg border border-slate-200 bg-white p-4">
          <div className="mb-2 flex justify-between">
            <h3 className="text-sm font-semibold">Record Version & Audit History</h3>
            <button onClick={() => setHistory(null)} className="text-xs underline">
              Close
            </button>
          </div>
          <pre className="max-h-72 overflow-auto rounded bg-slate-50 p-3 text-xs">
            {JSON.stringify(history, null, 2)}
          </pre>
        </div>
      )}
    </div>
  );
}
