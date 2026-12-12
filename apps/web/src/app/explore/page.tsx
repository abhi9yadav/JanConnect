"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { GeoEntity, publicGet } from "@/lib/api";

const LEVELS = [
  "DISTRICT",
  "TEHSIL",
  "BLOCK",
  "PARLIAMENTARY_CONSTITUENCY",
  "ASSEMBLY_CONSTITUENCY",
  "VILLAGE",
  "ULB",
  "WARD",
];

export default function ExplorePage() {
  const { lang, t } = useAppContext();
  const [level, setLevel] = useState("TEHSIL");

  const entitiesQuery = useQuery({
    queryKey: ["explore-entities", level],
    queryFn: () => publicGet<GeoEntity[]>(`/geography/entities?entity_type=${level}&limit=100`),
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-[#0f2942]">{t.navExplore}</h1>
        <div className="flex flex-wrap gap-1.5">
          {LEVELS.map((lv) => (
            <button
              key={lv}
              onClick={() => setLevel(lv)}
              className={`rounded-lg px-3 py-1.5 text-xs font-semibold ${
                level === lv
                  ? "bg-emerald-700 text-white"
                  : "border border-slate-300 bg-white text-slate-700 hover:bg-slate-50"
              }`}
            >
              {lv.replace(/_/g, " ")}
            </button>
          ))}
        </div>
      </div>

      {entitiesQuery.isLoading && <p className="text-sm text-slate-500">Loading areas...</p>}
      <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
        {entitiesQuery.data?.map((ent) => (
          <Link
            key={ent.id}
            href={`/area/${ent.id}`}
            className="rounded-lg border border-slate-200 bg-white p-4 hover:border-emerald-600"
          >
            <div className="font-semibold text-[#0f2942]">
              {lang === "hi" && ent.name_hi ? ent.name_hi : ent.name_en}
            </div>
            {ent.name_hi && <div className="text-xs text-slate-600">{ent.name_en}</div>}
            <div className="mt-2 text-xs text-slate-500">
              {ent.entity_type} {ent.external_code ? `• ${ent.external_code}` : ""}
            </div>
          </Link>
        ))}
      </div>
    </div>
  );
}
