"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { publicGet } from "@/lib/api";

interface SchemeItem {
  id: string;
  name: string;
  name_hi: string | null;
  department: string | null;
  category: string;
  summary: string | null;
  official_application_url: string | null;
  last_reviewed_at: string | null;
}

export default function SchemesPage() {
  const { lang, t } = useAppContext();
  const [q, setQ] = useState("");

  const query = useQuery({
    queryKey: ["schemes", q],
    queryFn: () =>
      publicGet<SchemeItem[]>(`/schemes?limit=50${q.trim() ? `&q=${encodeURIComponent(q.trim())}` : ""}`),
  });

  return (
    <div className="space-y-4">
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
        {t.schemeDisclaimer}
      </div>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-[#0f2942]">{t.navSchemes}</h1>
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Filter schemes..."
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
      </div>

      {query.isLoading && <p className="text-sm text-slate-500">Loading schemes...</p>}
      {query.data?.length === 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-600">
          No published schemes currently available in the catalog. Verified schemes imported via
          authorized datasets will appear here with official application links.
        </div>
      )}

      <div className="grid gap-3 md:grid-cols-2">
        {query.data?.map((s) => (
          <Link
            key={s.id}
            href={`/schemes/${s.id}`}
            className="rounded-lg border border-slate-200 bg-white p-4 hover:border-emerald-700"
          >
            <div className="text-xs font-semibold text-emerald-800">{s.category}</div>
            <h2 className="mt-1 font-semibold text-[#0f2942]">
              {lang === "hi" && s.name_hi ? s.name_hi : s.name}
            </h2>
            <p className="mt-1 text-xs text-slate-600">{s.summary || t.notAvailable}</p>
          </Link>
        ))}
      </div>
    </div>
  );
}
