"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { GeoEntity, publicGet } from "@/lib/api";

export default function OnboardingPage() {
  const { lang, t, followedAreas, followArea, unfollowArea, isFollowed } = useAppContext();
  const [query, setQuery] = useState("");
  const [entityType, setEntityType] = useState("");

  const searchQuery = useQuery({
    queryKey: ["geo-search", query, entityType],
    queryFn: () =>
      publicGet<GeoEntity[]>(
        `/geography/search?q=${encodeURIComponent(query.trim())}&limit=30${
          entityType ? `&entity_type=${encodeURIComponent(entityType)}` : ""
        }`
      ),
    enabled: query.trim().length >= 2,
  });

  const districtsQuery = useQuery({
    queryKey: ["geo-districts"],
    queryFn: () => publicGet<GeoEntity[]>("/geography/districts"),
  });

  return (
    <div className="space-y-6">
      <div className="rounded-xl border border-slate-200 bg-white p-5">
        <h1 className="text-xl font-bold text-[#0f2942]">{t.navOnboarding}</h1>
        <p className="mt-1 text-sm text-slate-600">
          {lang === "hi"
            ? "अपना जिला, तहसील, ब्लॉक, गाँव या निर्वाचन क्षेत्र मैन्युअल रूप से खोजें और फ़ॉलो करें। सटीक GPS की आवश्यकता नहीं है।"
            : "Manually search and follow your district, tehsil, block, village, ward, or constituency. No GPS required."}
        </p>

        <div className="mt-4 flex flex-col gap-3 sm:flex-row">
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder={t.searchPlaceholder}
            className="flex-1 rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          />
          <select
            value={entityType}
            onChange={(e) => setEntityType(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2.5 text-sm"
          >
            <option value="">All Levels</option>
            <option value="DISTRICT">District</option>
            <option value="TEHSIL">Tehsil</option>
            <option value="BLOCK">Block</option>
            <option value="VILLAGE">Village</option>
            <option value="WARD">Urban Ward</option>
            <option value="ASSEMBLY_CONSTITUENCY">Assembly Constituency</option>
            <option value="PARLIAMENTARY_CONSTITUENCY">Parliamentary Constituency</option>
          </select>
        </div>
      </div>

      {followedAreas.length > 0 && (
        <section className="rounded-xl border border-emerald-200 bg-emerald-50 p-4">
          <h2 className="text-sm font-bold text-emerald-950">{t.followedAreas}</h2>
          <div className="mt-2 flex flex-wrap gap-2">
            {followedAreas.map((a) => (
              <div
                key={a.id}
                className="flex items-center gap-2 rounded-full bg-white px-3 py-1.5 text-xs border border-emerald-200"
              >
                <Link href={`/area/${a.id}`} className="font-semibold text-emerald-900 underline">
                  {lang === "hi" && a.name_hi ? a.name_hi : a.name_en} ({a.entity_type})
                </Link>
                <button
                  onClick={() => unfollowArea(a.id)}
                  className="text-red-700 hover:underline"
                >
                  {t.unfollow}
                </button>
              </div>
            ))}
          </div>
        </section>
      )}

      {query.trim().length >= 2 ? (
        <section className="space-y-2">
          <h2 className="text-sm font-semibold text-slate-700">
            Search Results ({searchQuery.data?.length ?? 0})
          </h2>
          {searchQuery.isLoading && <p className="text-sm text-slate-500">Searching...</p>}
          <div className="grid gap-3 md:grid-cols-2">
            {searchQuery.data?.map((ent) => {
              const active = isFollowed(ent.id);
              return (
                <div
                  key={ent.id}
                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-4"
                >
                  <div>
                    <Link
                      href={`/area/${ent.id}`}
                      className="font-semibold text-[#0f2942] underline"
                    >
                      {ent.name_en}
                      {ent.name_hi ? ` / ${ent.name_hi}` : ""}
                    </Link>
                    <div className="mt-0.5 text-xs text-slate-500">
                      {ent.entity_type} {ent.external_code ? `• Code: ${ent.external_code}` : ""}
                    </div>
                  </div>
                  <button
                    onClick={() => (active ? unfollowArea(ent.id) : followArea(ent))}
                    className={`rounded-lg px-3 py-2 text-xs font-semibold ${
                      active
                        ? "border border-emerald-700 bg-emerald-50 text-emerald-900"
                        : "bg-emerald-700 text-white hover:bg-emerald-800"
                    }`}
                  >
                    {active ? t.following : t.followArea}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      ) : (
        <section className="space-y-3">
          <h2 className="text-sm font-semibold text-slate-700">Available Districts</h2>
          <div className="grid gap-3 md:grid-cols-2">
            {districtsQuery.data?.map((d) => {
              const active = isFollowed(d.id);
              return (
                <div
                  key={d.id}
                  className="flex items-center justify-between rounded-lg border border-slate-200 bg-white p-4"
                >
                  <div>
                    <Link href={`/area/${d.id}`} className="font-semibold text-[#0f2942] underline">
                      {d.name_en} {d.name_hi ? `/ ${d.name_hi}` : ""}
                    </Link>
                    <div className="text-xs text-slate-500">{d.entity_type}</div>
                  </div>
                  <button
                    onClick={() => (active ? unfollowArea(d.id) : followArea(d))}
                    className={`rounded-lg px-3 py-2 text-xs font-semibold ${
                      active
                        ? "border border-emerald-700 bg-emerald-50 text-emerald-900"
                        : "bg-emerald-700 text-white hover:bg-emerald-800"
                    }`}
                  >
                    {active ? t.following : t.followArea}
                  </button>
                </div>
              );
            })}
          </div>
        </section>
      )}
    </div>
  );
}
