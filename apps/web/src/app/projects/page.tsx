"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { ProjectItem, publicGet } from "@/lib/api";
import { formatINR } from "@/lib/i18n";

const CATEGORIES = [
  "",
  "ROADS",
  "WATER",
  "EDUCATION",
  "HEALTHCARE",
  "SANITATION",
  "ELECTRICITY",
  "HOUSING",
  "PUBLIC_TRANSPORTATION",
  "PARKS",
  "RURAL_DEVELOPMENT",
  "OTHER_INFRASTRUCTURE",
];

const STATUSES = [
  "",
  "PROPOSED",
  "APPROVED",
  "TENDER_ANNOUNCED",
  "TENDER_AWARDED",
  "IN_PROGRESS",
  "COMPLETED",
  "DELAYED",
  "CANCELLED",
  "UNKNOWN",
];

export default function ProjectsPage() {
  const { lang, t } = useAppContext();
  const [category, setCategory] = useState("");
  const [status, setStatus] = useState("");
  const [q, setQ] = useState("");

  const query = useQuery({
    queryKey: ["projects", category, status, q],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "50" });
      if (category) params.set("category", category);
      if (status) params.set("official_status", status);
      if (q.trim()) params.set("q", q.trim());
      return publicGet<ProjectItem[]>(`/projects?${params.toString()}`);
    },
  });

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold text-[#0f2942]">{t.navProjects}</h1>

      <div className="grid gap-3 rounded-xl border border-slate-200 bg-white p-4 md:grid-cols-3">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search project title or description..."
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <select
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          {CATEGORIES.map((c) => (
            <option key={c || "all"} value={c}>
              {c ? c.replace(/_/g, " ") : "All Categories"}
            </option>
          ))}
        </select>
        <select
          value={status}
          onChange={(e) => setStatus(e.target.value)}
          className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
        >
          {STATUSES.map((s) => (
            <option key={s || "all"} value={s}>
              {s ? s.replace(/_/g, " ") : "All Official Statuses"}
            </option>
          ))}
        </select>
      </div>

      {query.isLoading && <p className="text-sm text-slate-500">Loading projects...</p>}
      {query.data?.length === 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-500">
          No published projects match the selected filters.
        </div>
      )}

      <div className="space-y-3">
        {query.data?.map((p) => (
          <Link
            key={p.id}
            href={`/projects/${p.id}`}
            className="block rounded-lg border border-slate-200 bg-white p-4 hover:border-emerald-700"
          >
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded bg-[#0f2942] px-2 py-0.5 font-semibold text-white">
                {p.category.replace(/_/g, " ")}
              </span>
              <span className="rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">
                {p.official_status}
              </span>
              {p.financial_year && (
                <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">
                  FY {p.financial_year}
                </span>
              )}
            </div>
            <h2 className="mt-2 font-semibold text-slate-900">
              {lang === "hi" && p.project_name_hi ? p.project_name_hi : p.project_name}
            </h2>
            <div className="mt-2 flex flex-wrap gap-4 text-xs text-slate-600">
              <span>{p.department || "Department not specified"}</span>
              <span>
                {t.tenderValue}: <strong>{formatINR(p.tender_value, lang)}</strong>
              </span>
              <span>
                {t.sanctionedAmount}: <strong>{formatINR(p.sanctioned_amount, lang)}</strong>
              </span>
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
