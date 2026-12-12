"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";

export interface ReviewItem {
  review_id: string;
  target_type: string;
  target_id: string;
  reason: string;
  status: string;
  notes: string | null;
  target: Record<string, unknown>;
  raw_document: {
    id: string;
    source_url: string;
    sha256_checksum: string;
    storage_uri: string;
  } | null;
  evidence: Array<{ field_name: string; excerpt_text: string; source_url: string }>;
  geographic_mappings: Array<{ entity_id: string; name_en: string; certainty: string }>;
  open_conflicts: Array<{
    id: string;
    field_name: string;
    existing_value: string | null;
    incoming_value: string | null;
  }>;
}

export function ReviewQueuePanel({
  token,
  items,
  onRefresh,
}: {
  token: string;
  items: ReviewItem[];
  onRefresh: () => void;
}) {
  const [previewText, setPreviewText] = useState<string>("");
  const [feedback, setFeedback] = useState<string>("");

  async function decide(reviewId: string, action: "approve" | "reject") {
    try {
      await apiFetch(`/admin/reviews/${reviewId}/${action}`, token, {
        method: "POST",
        body: JSON.stringify({ notes: `Admin ${action} action`, publish: action === "approve" }),
      });
      setFeedback(`Review ${reviewId} ${action}d.`);
      onRefresh();
    } catch (e) {
      setFeedback(String(e));
    }
  }

  async function loadDocPreview(docId: string) {
    try {
      const res = await apiFetch<{ preview_text: string | null }>(
        `/admin/raw-documents/${docId}/preview`,
        token
      );
      setPreviewText(res.preview_text || "[No preview text available]");
    } catch (e) {
      setPreviewText(String(e));
    }
  }

  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between">
        <h2 className="text-lg font-semibold text-slate-900">Verification Review Queue</h2>
        <button
          onClick={onRefresh}
          className="rounded border border-slate-300 bg-white px-3 py-1.5 text-sm hover:bg-slate-50"
        >
          Refresh
        </button>
      </div>

      {feedback && (
        <div className="rounded border border-emerald-200 bg-emerald-50 p-3 text-sm text-emerald-900">
          {feedback}
        </div>
      )}

      {previewText && (
        <div className="rounded-lg border border-slate-300 bg-slate-900 p-4 text-xs text-slate-100">
          <div className="mb-2 flex justify-between">
            <span className="font-semibold">Original Document Preview</span>
            <button onClick={() => setPreviewText("")} className="underline">
              Close
            </button>
          </div>
          <pre className="max-h-60 overflow-auto whitespace-pre-wrap">{previewText}</pre>
        </div>
      )}

      {items.length === 0 ? (
        <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-500">
          No pending review tasks.
        </div>
      ) : (
        items.map((item) => (
          <div key={item.review_id} className="rounded-lg border border-slate-200 bg-white p-4 space-y-3">
            <div className="flex flex-wrap items-start justify-between gap-2">
              <div>
                <span className="rounded bg-amber-100 px-2 py-0.5 text-xs font-semibold text-amber-900">
                  {item.reason}
                </span>
                <span className="ml-2 font-mono text-xs text-slate-500">{item.target_type}</span>
                <h3 className="mt-1 font-semibold text-slate-900">
                  {String(item.target?.title || item.target_id)}
                </h3>
              </div>
              <div className="space-x-2">
                {item.raw_document && (
                  <button
                    onClick={() => loadDocPreview(item.raw_document!.id)}
                    className="rounded border border-slate-300 px-3 py-1 text-xs hover:bg-slate-50"
                  >
                    Preview Raw Doc
                  </button>
                )}
                <button
                  onClick={() => decide(item.review_id, "approve")}
                  className="rounded bg-emerald-700 px-3 py-1 text-xs font-medium text-white hover:bg-emerald-800"
                >
                  Approve & Publish
                </button>
                <button
                  onClick={() => decide(item.review_id, "reject")}
                  className="rounded bg-red-700 px-3 py-1 text-xs font-medium text-white hover:bg-red-800"
                >
                  Reject
                </button>
              </div>
            </div>

            {item.geographic_mappings.length > 0 && (
              <div className="text-xs text-slate-600">
                Geography:{" "}
                {item.geographic_mappings.map((g) => `${g.name_en} (${g.certainty})`).join(", ")}
              </div>
            )}

            {item.open_conflicts.length > 0 && (
              <div className="rounded bg-red-50 p-2 text-xs text-red-800">
                Conflicts:{" "}
                {item.open_conflicts
                  .map((c) => `${c.field_name}: ${c.existing_value} vs ${c.incoming_value}`)
                  .join("; ")}
              </div>
            )}

            <details className="text-xs">
              <summary className="cursor-pointer font-medium text-slate-700">
                Extracted JSON & Evidence
              </summary>
              <pre className="mt-2 overflow-auto rounded bg-slate-50 p-2">
                {JSON.stringify({ target: item.target, evidence: item.evidence }, null, 2)}
              </pre>
            </details>
          </div>
        ))
      )}
    </div>
  );
}
