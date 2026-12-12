"use client";

import { useCallback, useEffect, useState } from "react";
import { DataExplorerPanel } from "@/components/DataExplorerPanel";
import { ManualImportPanel } from "@/components/ManualImportPanel";
import { OverviewData, OverviewPanel } from "@/components/OverviewPanel";
import { ReviewItem, ReviewQueuePanel } from "@/components/ReviewQueuePanel";
import {
  IngestionRunItem,
  SourceItem,
  SourceManagerPanel,
} from "@/components/SourceManagerPanel";
import { API_BASE, apiFetch } from "@/lib/api";

type Tab = "overview" | "sources" | "reviews" | "explorer" | "import";

export default function AdminDashboardPage() {
  const [token, setToken] = useState<string>("");
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [userEmail, setUserEmail] = useState("");
  const [authError, setAuthError] = useState("");
  const [tab, setTab] = useState<Tab>("overview");
  const [busy, setBusy] = useState(false);

  const [overview, setOverview] = useState<OverviewData | null>(null);
  const [sources, setSources] = useState<SourceItem[]>([]);
  const [runs, setRuns] = useState<IngestionRunItem[]>([]);
  const [reviews, setReviews] = useState<ReviewItem[]>([]);

  const loadAll = useCallback(async (tok: string) => {
    if (!tok) return;
    const [ov, srcs, rns, revs] = await Promise.all([
      apiFetch<OverviewData>("/admin/overview", tok),
      apiFetch<SourceItem[]>("/admin/sources", tok),
      apiFetch<IngestionRunItem[]>("/admin/ingestion-runs?limit=20", tok),
      apiFetch<ReviewItem[]>("/admin/review-queue?status_filter=PENDING", tok),
    ]);
    setOverview(ov);
    setSources(srcs);
    setRuns(rns);
    setReviews(revs);
  }, []);

  useEffect(() => {
    if (token) {
      loadAll(token).catch((e) => setAuthError(String(e)));
    }
  }, [token, loadAll]);

  async function handleLogin(e: React.FormEvent) {
    e.preventDefault();
    setAuthError("");
    try {
      const resp = await fetch(`${API_BASE}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email, password }),
      });
      if (!resp.ok) {
        throw new Error("Invalid credentials or server unreachable");
      }
      const data = (await resp.json()) as { access_token: string; email: string };
      setToken(data.access_token);
      setUserEmail(data.email);
    } catch (err) {
      setAuthError(String(err));
    }
  }

  async function handlePublishStaged() {
    setBusy(true);
    try {
      await apiFetch("/admin/publish-staged", token, { method: "POST" });
      await loadAll(token);
    } finally {
      setBusy(false);
    }
  }

  if (!token) {
    return (
      <main className="mx-auto mt-20 max-w-md rounded-xl border border-slate-200 bg-white p-6 shadow-xs">
        <h1 className="text-xl font-bold text-slate-900">JanData Engine Admin</h1>
        <p className="mt-1 text-sm text-slate-600">
          Sign in with a DATA_REVIEWER, DISTRICT_ADMIN, or SUPER_ADMIN account.
        </p>
        <form onSubmit={handleLogin} className="mt-4 space-y-3">
          <div>
            <label className="block text-xs font-medium text-slate-700">Email</label>
            <input
              type="email"
              required
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">Password</label>
            <input
              type="password"
              required
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
            />
          </div>
          {authError && <p className="text-xs text-red-600">{authError}</p>}
          <button
            type="submit"
            className="w-full rounded bg-slate-900 py-2 text-sm font-medium text-white hover:bg-slate-800"
          >
            Sign In
          </button>
        </form>
      </main>
    );
  }

  const tabs: Array<{ id: Tab; label: string }> = [
    { id: "overview", label: "Overview" },
    { id: "sources", label: "Source Manager" },
    { id: "reviews", label: `Review Queue (${reviews.length})` },
    { id: "explorer", label: "Data Explorer" },
    { id: "import", label: "Manual Import" },
  ];

  return (
    <div className="min-h-screen">
      <header className="border-b border-slate-200 bg-white">
        <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3">
          <div>
            <span className="text-base font-bold text-slate-900">JanData Engine Console</span>
            <span className="ml-3 rounded bg-slate-100 px-2 py-0.5 text-xs text-slate-600">
              Internal Verification UI
            </span>
          </div>
          <div className="flex items-center gap-3 text-xs text-slate-600">
            <span>{userEmail}</span>
            <button
              onClick={() => setToken("")}
              className="rounded border border-slate-300 px-2 py-1 hover:bg-slate-50"
            >
              Sign out
            </button>
          </div>
        </div>
        <nav className="mx-auto flex max-w-7xl gap-2 px-4">
          {tabs.map((t) => (
            <button
              key={t.id}
              onClick={() => setTab(t.id)}
              className={`border-b-2 px-3 py-2 text-sm font-medium ${
                tab === t.id
                  ? "border-emerald-700 text-emerald-800"
                  : "border-transparent text-slate-600 hover:text-slate-900"
              }`}
            >
              {t.label}
            </button>
          ))}
        </nav>
      </header>

      <main className="mx-auto max-w-7xl p-4 md:p-6">
        {tab === "overview" && (
          <OverviewPanel data={overview} onPublishStaged={handlePublishStaged} busy={busy} />
        )}
        {tab === "sources" && (
          <SourceManagerPanel
            token={token}
            sources={sources}
            runs={runs}
            onRefresh={() => loadAll(token)}
          />
        )}
        {tab === "reviews" && (
          <ReviewQueuePanel token={token} items={reviews} onRefresh={() => loadAll(token)} />
        )}
        {tab === "explorer" && <DataExplorerPanel token={token} />}
        {tab === "import" && (
          <ManualImportPanel token={token} onCompleted={() => loadAll(token)} />
        )}
      </main>
    </div>
  );
}
