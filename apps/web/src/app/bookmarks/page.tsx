"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { API_BASE } from "@/lib/api";

interface BookmarkItem {
  id: string;
  target_type: string;
  target_id: string;
  created_at: string;
}

export default function BookmarksPage() {
  const { authToken } = useAppContext();

  const query = useQuery({
    queryKey: ["bookmarks", authToken],
    queryFn: async () => {
      const r = await fetch(`${API_BASE}/bookmarks`, {
        headers: { Authorization: `Bearer ${authToken}` },
      });
      if (!r.ok) throw new Error("Failed");
      return r.json() as Promise<BookmarkItem[]>;
    },
    enabled: Boolean(authToken),
  });

  return (
    <div className="space-y-4">
      <h1 className="text-xl font-bold text-[#0f2942]">Saved Bookmarks</h1>
      {!authToken ? (
        <div className="rounded-lg border border-slate-200 bg-white p-5 text-sm">
          Please{" "}
          <Link href="/profile" className="font-semibold text-emerald-700 underline">
            sign in
          </Link>{" "}
          to manage synced bookmarks.
        </div>
      ) : (
        <div className="space-y-2">
          {query.data?.length === 0 && (
            <p className="text-sm text-slate-500">No bookmarks saved yet.</p>
          )}
          {query.data?.map((b) => (
            <div key={b.id} className="rounded-lg border border-slate-200 bg-white p-3 text-sm">
              <span className="font-semibold">{b.target_type}</span> —{" "}
              <span className="font-mono text-xs">{b.target_id}</span>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
