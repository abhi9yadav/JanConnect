"use client";

import Link from "next/link";
import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { FeedItem, publicGet } from "@/lib/api";

export default function FeedPage() {
  const { lang, t, followedAreas } = useAppContext();
  const [itemType, setItemType] = useState("");
  const [selectedArea, setSelectedArea] = useState("");

  const areaIds = selectedArea || followedAreas.map((a) => a.id).join(",");

  const feedQuery = useQuery({
    queryKey: ["feed", areaIds, itemType],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "40" });
      if (areaIds) params.set("area_ids", areaIds);
      if (itemType) params.set("item_type", itemType);
      return publicGet<{ items: FeedItem[]; total: number }>(`/feed?${params.toString()}`);
    },
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-[#0f2942]">{t.navFeed}</h1>
        <div className="flex flex-wrap gap-2">
          <select
            value={itemType}
            onChange={(e) => setItemType(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Categories</option>
            <option value="PROJECT">Development Projects</option>
            <option value="NOTICE">Official Notices</option>
            <option value="TENDER">Tenders</option>
            <option value="SCHEME">Government Schemes</option>
          </select>

          {followedAreas.length > 0 && (
            <select
              value={selectedArea}
              onChange={(e) => setSelectedArea(e.target.value)}
              className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
            >
              <option value="">All Followed Areas</option>
              {followedAreas.map((a) => (
                <option key={a.id} value={a.id}>
                  {a.name_en} ({a.entity_type})
                </option>
              ))}
            </select>
          )}
        </div>
      </div>

      {feedQuery.isLoading && <p className="text-sm text-slate-500">Loading local feed...</p>}
      {feedQuery.data && feedQuery.data.items.length === 0 && (
        <div className="rounded-lg border border-slate-200 bg-white p-6 text-sm text-slate-600">
          No published records found for the current filter.
        </div>
      )}

      <div className="space-y-3">
        {feedQuery.data?.items.map((item) => (
          <article
            key={`${item.item_type}-${item.id}`}
            className="rounded-lg border border-slate-200 bg-white p-4"
          >
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded bg-[#0f2942] px-2 py-0.5 font-semibold text-white">
                {item.item_type}
              </span>
              <span className="rounded bg-emerald-50 px-2 py-0.5 font-medium text-emerald-800">
                {t.officialRecord}
              </span>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-slate-700">{item.status}</span>
              <span className="text-slate-500">{item.date}</span>
            </div>
            <Link
              href={item.href}
              className="mt-2 block text-base font-semibold text-slate-900 hover:text-emerald-800"
            >
              {lang === "hi" && item.title_hi ? item.title_hi : item.title}
            </Link>
            {item.summary && <p className="mt-1 text-sm text-slate-600">{item.summary}</p>}
            <div className="mt-3 flex flex-wrap items-center justify-between gap-2 text-xs text-slate-500">
              <span>{item.department || "Official Department"}</span>
              {item.source_url && (
                <a
                  href={item.source_url}
                  target="_blank"
                  rel="noreferrer"
                  className="font-medium text-emerald-700 underline"
                >
                  {t.sourceLabel} ↗
                </a>
              )}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
