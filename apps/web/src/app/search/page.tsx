"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { publicGet } from "@/lib/api";

interface SearchResult {
  query: string;
  geography: Array<{ id: string; name_en: string; name_hi: string | null; entity_type: string }>;
  projects: Array<{ id: string; project_name: string; category: string }>;
  notices: Array<{ id: string; title: string; notice_type: string }>;
  tenders: Array<{ id: string; title: string; nit_number: string | null }>;
  schemes: Array<{ id: string; name: string; category: string }>;
}

export default function SearchPage() {
  const { t } = useAppContext();
  const [input, setInput] = useState("");
  const [submitted, setSubmitted] = useState("");

  const searchQuery = useQuery({
    queryKey: ["unified-search", submitted],
    queryFn: () => publicGet<SearchResult>(`/search?q=${encodeURIComponent(submitted)}`),
    enabled: submitted.trim().length >= 1,
  });

  function onSubmit(e: React.FormEvent) {
    e.preventDefault();
    setSubmitted(input.trim());
  }

  return (
    <div className="space-y-5">
      <h1 className="text-xl font-bold text-[#0f2942]">{t.navSearch}</h1>
      <form onSubmit={onSubmit} className="flex gap-2">
        <input
          value={input}
          onChange={(e) => setInput(e.target.value)}
          placeholder={t.searchPlaceholder}
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2.5 text-sm"
        />
        <button
          type="submit"
          className="rounded-lg bg-[#0f2942] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#173b5e]"
        >
          {t.navSearch}
        </button>
      </form>

      {searchQuery.isLoading && <p className="text-sm text-slate-500">Searching...</p>}
      {searchQuery.data && (
        <div className="grid gap-4 md:grid-cols-2">
          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-bold text-[#0f2942]">
              Locations ({searchQuery.data.geography.length})
            </h2>
            <ul className="mt-2 space-y-1.5 text-sm">
              {searchQuery.data.geography.map((g) => (
                <li key={g.id}>
                  <Link href={`/area/${g.id}`} className="text-emerald-800 underline">
                    {g.name_en} {g.name_hi ? `/ ${g.name_hi}` : ""} ({g.entity_type})
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-bold text-[#0f2942]">
              Projects ({searchQuery.data.projects.length})
            </h2>
            <ul className="mt-2 space-y-1.5 text-sm">
              {searchQuery.data.projects.map((p) => (
                <li key={p.id}>
                  <Link href={`/projects/${p.id}`} className="text-emerald-800 underline">
                    {p.project_name}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-bold text-[#0f2942]">
              Notices ({searchQuery.data.notices.length})
            </h2>
            <ul className="mt-2 space-y-1.5 text-sm">
              {searchQuery.data.notices.map((n) => (
                <li key={n.id}>
                  <Link href="/notices" className="text-slate-800 underline">
                    {n.title}
                  </Link>
                </li>
              ))}
            </ul>
          </div>

          <div className="rounded-lg border border-slate-200 bg-white p-4">
            <h2 className="text-sm font-bold text-[#0f2942]">
              Tenders ({searchQuery.data.tenders.length})
            </h2>
            <ul className="mt-2 space-y-1.5 text-sm">
              {searchQuery.data.tenders.map((td) => (
                <li key={td.id}>
                  <Link href="/tenders" className="text-slate-800 underline">
                    {td.title}
                  </Link>
                </li>
              ))}
            </ul>
          </div>
        </div>
      )}
    </div>
  );
}
