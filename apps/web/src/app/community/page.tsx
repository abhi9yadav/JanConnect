"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { publicGet } from "@/lib/api";

interface CommunityItem {
  id: string;
  entity_id: string;
  slug: string;
  name_en: string;
  name_hi: string | null;
  community_type: string;
  description: string | null;
}

export default function CommunityDirectoryPage() {
  const { lang, t } = useAppContext();
  const [q, setQ] = useState("");
  const [ctype, setCtype] = useState("DISTRICT");

  const query = useQuery({
    queryKey: ["communities", ctype, q],
    queryFn: () => {
      const p = new URLSearchParams({ limit: "60" });
      if (ctype && !q.trim()) p.set("community_type", ctype);
      if (q.trim()) p.set("q", q.trim());
      return publicGet<CommunityItem[]>(`/communities?${p.toString()}`);
    },
  });

  return (
    <div className="space-y-4">
      <div>
        <h1 className="text-xl font-bold text-[#0f2942]">
          {t.navChaupal} — {lang === "hi" ? "डिजिटल चौपाल" : "Digital Chaupal"}
        </h1>
        <p className="text-xs text-slate-600">
          Verified geographic communities for civic discussion, questions, and polls.
        </p>
      </div>

      <div className="flex flex-wrap gap-3">
        <input
          value={q}
          onChange={(e) => setQ(e.target.value)}
          placeholder="Search community (e.g. Prayagraj, Karchhana, Chaka)..."
          className="flex-1 rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        />
        <select
          value={ctype}
          onChange={(e) => setCtype(e.target.value)}
          className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
        >
          <option value="">All Levels</option>
          <option value="DISTRICT">District</option>
          <option value="BLOCK">Block</option>
          <option value="ASSEMBLY_CONSTITUENCY">Assembly Constituency</option>
          <option value="PARLIAMENTARY_CONSTITUENCY">Parliamentary Constituency</option>
          <option value="VILLAGE">Village</option>
        </select>
      </div>

      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {query.data?.map((c) => (
          <Link
            key={c.id}
            href={`/community/${c.id}`}
            className="rounded-lg border border-slate-200 bg-white p-4 hover:border-emerald-700"
          >
            <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold text-slate-700">
              {c.community_type}
            </span>
            <h2 className="mt-2 font-semibold text-[#0f2942]">
              {lang === "hi" && c.name_hi ? c.name_hi : c.name_en}
            </h2>
            {c.description && <p className="mt-1 text-xs text-slate-600">{c.description}</p>}
          </Link>
        ))}
      </div>
    </div>
  );
}
