"use client";

import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { publicGet } from "@/lib/api";

interface SchemeDetail {
  id: string;
  name: string;
  name_hi: string | null;
  department: string | null;
  category: string;
  summary: string | null;
  summary_hi: string | null;
  benefits_text: string | null;
  required_documents: string[];
  application_process: string | null;
  official_application_url: string | null;
  last_reviewed_at: string | null;
  source_references: Array<{ source_url?: string }>;
  eligibility_rules: Array<{ rule_key: string; description: string }>;
  disclaimer: string;
}

export default function SchemeDetailPage() {
  const { schemeId } = useParams<{ schemeId: string }>();
  const { lang, t } = useAppContext();

  const query = useQuery({
    queryKey: ["scheme", schemeId],
    queryFn: () => publicGet<SchemeDetail>(`/schemes/${schemeId}`),
  });

  if (query.isLoading) return <p className="text-sm text-slate-500">Loading scheme...</p>;
  if (query.isError || !query.data) {
    return <p className="text-sm text-red-700">Published scheme not found.</p>;
  }

  const s = query.data;

  return (
    <div className="space-y-5">
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
        {s.disclaimer}
      </div>

      <section className="rounded-xl border border-slate-200 bg-white p-5 space-y-3">
        <span className="rounded bg-emerald-50 px-2 py-0.5 text-xs font-semibold text-emerald-900">
          {s.category}
        </span>
        <h1 className="text-2xl font-bold text-[#0f2942]">
          {lang === "hi" && s.name_hi ? s.name_hi : s.name}
        </h1>
        <p className="text-sm text-slate-700">
          {lang === "hi" && s.summary_hi ? s.summary_hi : s.summary || t.notAvailable}
        </p>

        <div className="grid gap-4 pt-3 md:grid-cols-2">
          <div className="rounded-lg bg-slate-50 p-3">
            <h2 className="text-xs font-bold uppercase text-slate-600">Benefits</h2>
            <p className="mt-1 text-sm">{s.benefits_text || t.notAvailable}</p>
          </div>
          <div className="rounded-lg bg-slate-50 p-3">
            <h2 className="text-xs font-bold uppercase text-slate-600">Application Process</h2>
            <p className="mt-1 text-sm">{s.application_process || t.notAvailable}</p>
          </div>
        </div>

        <div>
          <h2 className="text-xs font-bold uppercase text-slate-600">Required Documents</h2>
          {s.required_documents.length > 0 ? (
            <ul className="mt-1 list-disc pl-5 text-sm">
              {s.required_documents.map((d) => (
                <li key={d}>{d}</li>
              ))}
            </ul>
          ) : (
            <p className="text-sm text-slate-500">{t.notAvailable}</p>
          )}
        </div>

        {s.source_references?.map(ref=>ref.source_url?.startsWith("https://") &&
          <a key={ref.source_url} className="block text-sm font-bold text-emerald-800 underline" href={ref.source_url}>{t.sourceLabel} ↗</a>)}
        {s.official_application_url && (
          <a
            href={s.official_application_url}
            target="_blank"
            rel="noreferrer"
            className="inline-block rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800"
          >
            Official Application Portal ↗
          </a>
        )}
      </section>
    </div>
  );
}
