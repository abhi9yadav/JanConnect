"use client";

import { useState } from "react";
import { apiFetch } from "@/lib/api";

export function ManualImportPanel({
  token,
  onCompleted,
}: {
  token: string;
  onCompleted: () => void;
}) {
  const [file, setFile] = useState<File | null>(null);
  const [recordType, setRecordType] = useState("GOVERNMENT_SCHEME");
  const [result, setResult] = useState<Record<string, unknown> | null>(null);
  const [error, setError] = useState("");

  async function submitImport(confirm: boolean) {
    if (!file) {
      setError("Please select a .csv, .xlsx, or .pdf file first.");
      return;
    }
    setError("");
    const form = new FormData();
    form.append("file", file);
    form.append("record_type", recordType);
    form.append("confirm", String(confirm));
    form.append("district_key", "prayagraj");

    try {
      const res = await apiFetch<Record<string, unknown>>("/admin/imports", token, {
        method: "POST",
        body: form,
      });
      setResult(res);
      if (confirm) onCompleted();
    } catch (e) {
      setError(String(e));
    }
  }

  async function rollbackImport() {
    if (!result?.raw_document_id) return;
    const res = await apiFetch<Record<string, unknown>>(
      `/admin/imports/${result.raw_document_id}/rollback`,
      token,
      { method: "POST" }
    );
    setResult({ ...result, rollback_result: res });
    onCompleted();
  }

  return (
    <div className="space-y-4">
      <h2 className="text-lg font-semibold text-slate-900">
        Authorized Manual Import (CSV / Excel / PDF)
      </h2>
      <div className="rounded-lg border border-slate-200 bg-white p-4 space-y-4">
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="block text-xs font-medium text-slate-700">Record Type</label>
            <select
              value={recordType}
              onChange={(e) => setRecordType(e.target.value)}
              className="mt-1 w-full rounded border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="DEVELOPMENT_PROJECT">DEVELOPMENT_PROJECT</option>
              <option value="GOVERNMENT_NOTICE">GOVERNMENT_NOTICE</option>
              <option value="TENDER">TENDER</option>
              <option value="GOVERNMENT_SCHEME">GOVERNMENT_SCHEME</option>
            </select>
          </div>
          <div>
            <label className="block text-xs font-medium text-slate-700">
              File (.csv, .xlsx, .pdf)
            </label>
            <input
              type="file"
              accept=".csv,.xlsx,.pdf"
              onChange={(e) => setFile(e.target.files?.[0] || null)}
              className="mt-1 block w-full text-sm"
            />
          </div>
        </div>

        <div className="flex flex-wrap gap-2">
          <button
            onClick={() => submitImport(false)}
            className="rounded border border-slate-300 px-4 py-2 text-sm font-medium hover:bg-slate-50"
          >
            Preview & Check Duplicates
          </button>
          <button
            onClick={() => submitImport(true)}
            className="rounded bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800"
          >
            Confirm & Stage Import
          </button>
          {Boolean(result?.raw_document_id) && (
            <button
              onClick={rollbackImport}
              className="rounded bg-red-700 px-4 py-2 text-sm font-medium text-white hover:bg-red-800"
            >
              Rollback Import
            </button>
          )}
        </div>

        {error && <p className="text-sm text-red-600">{error}</p>}

        {result && (
          <pre className="max-h-96 overflow-auto rounded bg-slate-50 p-3 text-xs">
            {JSON.stringify(result, null, 2)}
          </pre>
        )}
      </div>
    </div>
  );
}
