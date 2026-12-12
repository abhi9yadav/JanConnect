"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { ProjectItem, publicGet } from "@/lib/api";
import { formatINR } from "@/lib/i18n";

interface TimelineEvent {
  id: string;
  event_type: string;
  event_date: string | null;
  title: string;
  description: string | null;
  provenance_label: string;
  source_url: string | null;
}

interface CitizenObs {
  id: string;
  title: string;
  description: string;
  observation_date: string;
  provenance_label: string;
}

export default function ProjectDetailPage() {
  const { projectId } = useParams<{ projectId: string }>();
  const { lang, t } = useAppContext();

  const projQuery = useQuery({
    queryKey: ["project", projectId],
    queryFn: () => publicGet<ProjectItem>(`/projects/${projectId}`),
  });
  const timelineQuery = useQuery({
    queryKey: ["project-timeline", projectId],
    queryFn: () => publicGet<TimelineEvent[]>(`/projects/${projectId}/timeline`),
  });
  const reportsQuery = useQuery({
    queryKey: ["project-reports", projectId],
    queryFn: () => publicGet<CitizenObs[]>(`/projects/${projectId}/reports`),
  });

  if (projQuery.isLoading) return <p className="text-sm text-slate-500">Loading project...</p>;
  if (projQuery.isError || !projQuery.data) {
    return <p className="text-sm text-red-700">Published project not found.</p>;
  }

  const p = projQuery.data;

  const financials = [
    { label: t.sanctionedAmount, value: formatINR(p.sanctioned_amount, lang) },
    { label: t.tenderValue, value: formatINR(p.tender_value, lang) },
    { label: t.awardedAmount, value: formatINR(p.awarded_contract_amount, lang) },
    { label: t.releasedAmount, value: formatINR(p.released_amount, lang) },
    { label: t.actualExpenditure, value: formatINR(p.actual_expenditure, lang) },
  ];

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <span className="rounded bg-[#0f2942] px-2 py-0.5 font-semibold text-white">
            {p.category.replace(/_/g, " ")}
          </span>
          <span className="rounded bg-emerald-50 px-2 py-0.5 font-semibold text-emerald-900">
            {t.officialStatus}: {p.official_status}
          </span>
          <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
            {p.provenance_label}
          </span>
        </div>

        <h1 className="mt-3 text-xl font-bold text-[#0f2942] md:text-2xl">
          {lang === "hi" && p.project_name_hi ? p.project_name_hi : p.project_name}
        </h1>
        <p className="mt-2 text-sm text-slate-700">{p.description || t.notAvailable}</p>

        <div className="mt-4 grid gap-3 text-xs text-slate-600 sm:grid-cols-3">
          <div>
            Department: <strong>{p.department || t.notAvailable}</strong>
          </div>
          <div>
            Reference: <strong>{p.external_project_reference || t.notAvailable}</strong>
          </div>
          <div>
            Financial Year: <strong>{p.financial_year || t.notAvailable}</strong>
          </div>
        </div>

        {p.locations && p.locations.length > 0 && (
          <div className="mt-4 flex flex-wrap gap-2">
            {p.locations.map((loc) => (
              <Link
                key={loc.entity_id}
                href={`/area/${loc.entity_id}`}
                className="rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-800 hover:bg-emerald-50"
              >
                {loc.name_en} ({loc.entity_type})
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-base font-bold text-[#0f2942]">Financial Breakdown</h2>
        <div className="mt-3 grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
          {financials.map((f) => (
            <div key={f.label} className="rounded-lg bg-slate-50 p-3">
              <div className="text-xs text-slate-500">{f.label}</div>
              <div className="mt-1 text-sm font-bold text-slate-900">{f.value}</div>
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-base font-bold text-[#0f2942]">{t.timelineTitle}</h2>
        <div className="mt-4 space-y-4 border-l-2 border-emerald-700 pl-4">
          {timelineQuery.data?.map((ev) => (
            <div key={ev.id} className="space-y-1">
              <div className="flex flex-wrap items-center gap-2 text-xs">
                <span className="font-semibold text-emerald-800">{ev.event_type}</span>
                <span className="text-slate-500">{ev.event_date || t.notAvailable}</span>
                <span className="rounded bg-slate-100 px-1.5 py-0.5">{ev.provenance_label}</span>
              </div>
              <div className="text-sm font-medium text-slate-900">{ev.title}</div>
              {ev.source_url && (
                <a
                  href={ev.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs font-medium text-emerald-700 underline"
                >
                  {t.sourceLabel} ↗
                </a>
              )}
            </div>
          ))}
        </div>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-base font-bold text-[#0f2942]">Original Source Documents</h2>
        <ul className="mt-2 space-y-1 text-xs">
          {p.source_references.map((ref, idx) => (
            <li key={idx}>
              {ref.source_url ? (
                <a
                  href={ref.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-emerald-700 underline break-all"
                >
                  {ref.source_url} ↗
                </a>
              ) : (
                t.notAvailable
              )}
            </li>
          ))}
        </ul>
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <h2 className="text-base font-bold text-[#0f2942]">{t.citizenContent}</h2>
        {reportsQuery.data && reportsQuery.data.length > 0 ? (
          <div className="mt-3 space-y-3">
            {reportsQuery.data.map((r) => (
              <div key={r.id} className="rounded-lg bg-slate-50 p-3 text-sm">
                <div className="text-xs font-semibold text-amber-800">
                  {r.provenance_label} • {r.observation_date}
                </div>
                <div className="font-semibold text-slate-900">{r.title}</div>
                <p className="text-slate-700">{r.description}</p>
              </div>
            ))}
          </div>
        ) : (
          <p className="mt-2 text-sm text-slate-500">
            No citizen ground-reality reports submitted for this project yet.
          </p>
        )}
      </section>
    </div>
  );
}
