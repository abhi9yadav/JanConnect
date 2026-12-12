"use client";

export interface OverviewData {
  sources: {
    total: number;
    active: number;
    failed_or_degraded: number;
    last_successful_sync_utc: string | null;
  };
  bronze_raw_documents: number;
  silver_extracted_records: number;
  records: {
    collected_total: number;
    published_total: number;
    projects: { total: number; published: number };
    notices: { total: number; published: number };
    tenders: { total: number; published: number };
    schemes: { total: number; published: number };
  };
  verification: {
    pending_review_tasks: number;
    open_data_conflicts: number;
    source_attribution_rate: number;
  };
  geography: {
    total_entities: number;
    unresolved_entities: number;
  };
}

export function OverviewPanel({
  data,
  onPublishStaged,
  busy,
}: {
  data: OverviewData | null;
  onPublishStaged: () => void;
  busy: boolean;
}) {
  if (!data) {
    return <p className="text-sm text-slate-500">Loading pipeline overview...</p>;
  }

  const cards = [
    { label: "Total Data Sources", value: data.sources.total },
    { label: "Active Sources", value: data.sources.active },
    { label: "Failed / Degraded Sources", value: data.sources.failed_or_degraded },
    { label: "Bronze Raw Documents", value: data.bronze_raw_documents },
    { label: "Canonical Records Collected", value: data.records.collected_total },
    { label: "Gold Records Published", value: data.records.published_total },
    { label: "Pending Review Tasks", value: data.verification.pending_review_tasks },
    { label: "Unresolved Geo Entities", value: data.geography.unresolved_entities },
  ];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h2 className="text-lg font-semibold text-slate-900">JanData Engine Overview</h2>
          <p className="text-sm text-slate-600">
            Last successful sync:{" "}
            <span className="font-mono">
              {data.sources.last_successful_sync_utc || "No sync recorded"}
            </span>
          </p>
        </div>
        <button
          onClick={onPublishStaged}
          disabled={busy}
          className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
        >
          {busy ? "Publishing..." : "Publish Clean Verified Official Records"}
        </button>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-4">
        {cards.map((c) => (
          <div key={c.label} className="rounded-lg border border-slate-200 bg-white p-4 shadow-xs">
            <div className="text-xs font-medium uppercase tracking-wide text-slate-500">
              {c.label}
            </div>
            <div className="mt-2 text-2xl font-bold text-slate-900">{c.value}</div>
          </div>
        ))}
      </div>

      <div className="rounded-lg border border-slate-200 bg-white p-4">
        <h3 className="text-sm font-semibold text-slate-800">Coverage Breakdown by Entity Type</h3>
        <div className="mt-3 grid grid-cols-2 gap-4 text-sm md:grid-cols-4">
          <div>
            Projects: <strong>{data.records.projects.published}</strong> /{" "}
            {data.records.projects.total}
          </div>
          <div>
            Notices: <strong>{data.records.notices.published}</strong> /{" "}
            {data.records.notices.total}
          </div>
          <div>
            Tenders: <strong>{data.records.tenders.published}</strong> /{" "}
            {data.records.tenders.total}
          </div>
          <div>
            Schemes: <strong>{data.records.schemes.published}</strong> /{" "}
            {data.records.schemes.total}
          </div>
        </div>
        <p className="mt-3 text-xs text-slate-500">
          Source attribution rate on published official records:{" "}
          <strong>{(data.verification.source_attribution_rate * 100).toFixed(1)}%</strong> | Total
          geography entities: <strong>{data.geography.total_entities}</strong>
        </p>
      </div>
    </div>
  );
}
