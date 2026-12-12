"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { FeedItem, GeoEntity, publicGet } from "@/lib/api";

export default function HomePage() {
  const { lang, t, followedAreas } = useAppContext();

  const districtsQuery = useQuery({
    queryKey: ["districts"],
    queryFn: () => publicGet<GeoEntity[]>("/geography/districts"),
  });

  const areaParam = followedAreas.map((a) => a.id).join(",");
  const feedQuery = useQuery({
    queryKey: ["home-feed", areaParam],
    queryFn: () =>
      publicGet<{ items: FeedItem[]; total: number }>(
        `/feed?limit=8${areaParam ? `&area_ids=${encodeURIComponent(areaParam)}` : ""}`
      ),
  });

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs md:p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div className="max-w-2xl space-y-2">
            <h1 className="text-2xl font-bold text-[#0f2942]">
              {lang === "hi"
                ? "अपने क्षेत्र के विकास कार्यों, निविदाओं और सरकारी सूचनाओं को जानें"
                : "Discover Local Development Works, Tenders & Official Notices"}
            </h1>
            <p className="text-sm text-slate-600">
              {lang === "hi"
                ? "प्रत्येक जानकारी मूल सरकारी स्रोत से जुड़ी है। अतिथि के रूप में बिना लॉगिन के सभी सार्वजनिक अभिलेख देखें।"
                : "Every official record is linked to its original government source. Browse all public civic records without logging in."}
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/onboarding"
              className="rounded-lg bg-emerald-700 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-800"
            >
              {t.navOnboarding}
            </Link>
            <Link
              href="/projects"
              className="rounded-lg border border-slate-300 bg-white px-4 py-2.5 text-sm font-semibold text-slate-800 hover:bg-slate-50"
            >
              {t.navProjects}
            </Link>
          </div>
        </div>

        {followedAreas.length > 0 ? (
          <div className="mt-4 flex flex-wrap items-center gap-2 border-t border-slate-100 pt-4">
            <span className="text-xs font-semibold text-slate-600">{t.followedAreas}:</span>
            {followedAreas.map((area) => (
              <Link
                key={area.id}
                href={`/area/${area.id}`}
                className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-medium text-emerald-900 hover:bg-emerald-100"
              >
                {lang === "hi" && area.name_hi ? area.name_hi : area.name_en} ({area.entity_type})
              </Link>
            ))}
          </div>
        ) : (
          <div className="mt-4 rounded-lg bg-slate-50 p-3 text-xs text-slate-700">
            {t.noFollowedAreas}{" "}
            {districtsQuery.data?.map((d) => (
              <Link
                key={d.id}
                href={`/area/${d.id}`}
                className="ml-2 font-semibold text-emerald-800 underline"
              >
                {lang === "hi" && d.name_hi ? d.name_hi : d.name_en}
              </Link>
            ))}
          </div>
        )}
      </section>

      <section className="space-y-3">
        <div className="flex items-center justify-between">
          <h2 className="text-lg font-bold text-[#0f2942]">
            {lang === "hi" ? "ताज़ा स्थानीय अपडेट" : "Latest Civic Updates"}
          </h2>
          <Link href="/feed" className="text-sm font-semibold text-emerald-700 underline">
            {lang === "hi" ? "पूरा फ़ीड देखें →" : "View Full Feed →"}
          </Link>
        </div>

        {feedQuery.isLoading && (
          <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-500">
            Loading updates...
          </div>
        )}
        {feedQuery.isError && (
          <div className="rounded-lg border border-red-200 bg-red-50 p-4 text-sm text-red-800">
            Unable to load updates right now. Please verify the backend API is running.
          </div>
        )}
        {feedQuery.data && (
          <div className="grid gap-3 md:grid-cols-2">
            {feedQuery.data.items.map((item) => (
              <article
                key={`${item.item_type}-${item.id}`}
                className="flex flex-col justify-between rounded-lg border border-slate-200 bg-white p-4"
              >
                <div>
                  <div className="flex flex-wrap items-center gap-2 text-xs">
                    <span className="rounded bg-[#0f2942] px-2 py-0.5 font-semibold text-white">
                      {item.item_type}
                    </span>
                    <span className="rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">
                      {t.officialRecord}
                    </span>
                    <span className="text-slate-500">{item.date}</span>
                  </div>
                  <Link
                    href={item.href}
                    className="mt-2 block text-sm font-semibold text-slate-900 hover:text-emerald-800"
                  >
                    {lang === "hi" && item.title_hi ? item.title_hi : item.title}
                  </Link>
                  {item.department && (
                    <p className="mt-1 text-xs text-slate-500">{item.department}</p>
                  )}
                </div>
                {item.source_url && (
                  <div className="mt-3 pt-2 border-t border-slate-100">
                    <a
                      href={item.source_url}
                      target="_blank"
                      rel="noreferrer"
                      className="text-xs font-medium text-emerald-700 underline"
                    >
                      {t.sourceLabel} ↗
                    </a>
                  </div>
                )}
              </article>
            ))}
          </div>
        )}
      </section>
    </div>
  );
}
