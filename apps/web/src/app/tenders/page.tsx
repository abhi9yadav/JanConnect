"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { publicGet } from "@/lib/api";
import { formatINR } from "@/lib/i18n";

interface TenderItem {
  id: string;
  project_id: string | null;
  nit_number: string | null;
  title: string;
  department: string | null;
  estimated_value_inr: string | null;
  published_date: string | null;
  closing_date: string | null;
  status: string;
  source_url: string;
  attachment_urls: string[];
}

export default function TendersPage() {
  const { lang, t } = useAppContext();
  const [status, setStatus] = useState("");

  const query = useQuery({
    queryKey: ["tenders", status],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "60" });
      if (status) params.set("status", status);
      return publicGet<TenderItem[]>(`/tenders?${params.toString()}`);
    },
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-[#0f2942]">{t.navTenders}</h1>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Tenders</option>
          <option value="OPEN">OPEN</option>
          <option value="CLOSED">CLOSED / ARCHIVED</option>
        </select>
      </div>

      {query.isLoading && <p className="text-sm text-slate-500">Loading tenders...</p>}

      <div className="space-y-3">
        {query.data?.map((td) => (
          <article key={td.id} className="rounded-lg border border-slate-200 bg-white p-4">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded bg-[#0f2942] px-2 py-0.5 font-semibold text-white">
                {td.status}
              </span>
              {td.nit_number && (
                <span className="rounded bg-slate-100 px-2 py-0.5 font-mono">
                  NIT: {td.nit_number}
                </span>
              )}
              <span className="text-slate-500">
                Published: {td.published_date || t.notAvailable}
                {td.closing_date ? ` • Closing: ${td.closing_date}` : ""}
              </span>
            </div>
            <h2 className="mt-2 font-semibold text-slate-900">{td.title}</h2>
            <div className="mt-2 text-xs text-slate-600">
              {td.department || "Official Department"} • {t.tenderValue}:{" "}
              <strong>{formatINR(td.estimated_value_inr, lang)}</strong>
            </div>
            <div className="mt-3 flex flex-wrap items-center gap-4 text-xs">
              {td.project_id && (
                <Link
                  href={`/projects/${td.project_id}`}
                  className="font-semibold text-[#0f2942] underline"
                >
                  View Linked Project →
                </Link>
              )}
              <a
                href={td.source_url}
                target="_blank"
                rel="noreferrer"
                className="font-semibold text-emerald-700 underline"
              >
                {t.sourceLabel} ↗
              </a>
              {td.attachment_urls.map((url, idx) => (
                <a
                  key={url}
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-slate-700 underline"
                >
                  Tender PDF {idx + 1} ↗
                </a>
              ))}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
