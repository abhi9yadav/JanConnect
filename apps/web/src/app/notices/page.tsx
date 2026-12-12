"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { publicGet } from "@/lib/api";

interface NoticeItem {
  id: string;
  notice_type: string;
  title: string;
  title_hi: string | null;
  description: string | null;
  department: string | null;
  published_date: string | null;
  expiry_date: string | null;
  is_archived: boolean;
  source_url: string;
  attachment_urls: string[];
}

export default function NoticesPage() {
  const { lang, t } = useAppContext();
  const [noticeType, setNoticeType] = useState("");
  const [includeArchived, setIncludeArchived] = useState(true);

  const query = useQuery({
    queryKey: ["notices", noticeType, includeArchived],
    queryFn: () => {
      const params = new URLSearchParams({ limit: "60", include_archived: String(includeArchived) });
      if (noticeType) params.set("notice_type", noticeType);
      return publicGet<NoticeItem[]>(`/notices?${params.toString()}`);
    },
  });

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-xl font-bold text-[#0f2942]">{t.navNotices}</h1>
        <div className="flex flex-wrap items-center gap-3">
          <select
            value={noticeType}
            onChange={(e) => setNoticeType(e.target.value)}
            className="rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm"
          >
            <option value="">All Types</option>
            <option value="ANNOUNCEMENT">Announcement</option>
            <option value="RECRUITMENT">Recruitment</option>
            <option value="MUNICIPAL_DOCUMENT">Municipal Document</option>
          </select>
          <label className="flex items-center gap-1.5 text-xs text-slate-700">
            <input
              type="checkbox"
              checked={includeArchived}
              onChange={(e) => setIncludeArchived(e.target.checked)}
            />
            Include archived
          </label>
        </div>
      </div>

      {query.isLoading && <p className="text-sm text-slate-500">Loading notices...</p>}

      <div className="space-y-3">
        {query.data?.map((n) => (
          <article key={n.id} className="rounded-lg border border-slate-200 bg-white p-4">
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <span className="rounded bg-[#0f2942] px-2 py-0.5 font-semibold text-white">
                {n.notice_type}
              </span>
              {n.is_archived && (
                <span className="rounded bg-amber-100 px-2 py-0.5 font-medium text-amber-900">
                  ARCHIVED
                </span>
              )}
              <span className="text-slate-500">
                Published: {n.published_date || t.notAvailable}
                {n.expiry_date ? ` • Expires: ${n.expiry_date}` : ""}
              </span>
            </div>
            <h2 className="mt-2 font-semibold text-slate-900">
              {lang === "hi" && n.title_hi ? n.title_hi : n.title}
            </h2>
            {n.description && <p className="mt-1 text-sm text-slate-600">{n.description}</p>}
            <div className="mt-3 flex flex-wrap items-center gap-4 text-xs">
              <a
                href={n.source_url}
                target="_blank"
                rel="noreferrer"
                className="font-semibold text-emerald-700 underline"
              >
                {t.sourceLabel} ↗
              </a>
              {n.attachment_urls.map((url, idx) => (
                <a
                  key={url}
                  href={url}
                  target="_blank"
                  rel="noreferrer"
                  className="text-slate-700 underline"
                >
                  Attachment {idx + 1} (PDF) ↗
                </a>
              ))}
            </div>
          </article>
        ))}
      </div>
    </div>
  );
}
