"use client";

import Link from "next/link";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { API_BASE } from "@/lib/api";

interface NotificationItem {
  id: string;
  category: string;
  title: string;
  body: string;
  link_url: string | null;
  is_read: boolean;
  created_at: string;
}

interface PreferenceItem {
  category: string;
  in_app_enabled: boolean;
  push_enabled: boolean;
}

export default function NotificationsPage() {
  const { authToken } = useAppContext();

  const notifQuery = useQuery({
    queryKey: ["notifications", authToken],
    queryFn: async () => {
      const r = await fetch(`${API_BASE}/notifications`, {
        headers: { Authorization: `Bearer ${authToken}` },
      });
      if (!r.ok) throw new Error("Failed");
      return r.json() as Promise<NotificationItem[]>;
    },
    enabled: Boolean(authToken),
  });

  const prefQuery = useQuery({
    queryKey: ["notification-prefs", authToken],
    queryFn: async () => {
      const r = await fetch(`${API_BASE}/notifications/preferences`, {
        headers: { Authorization: `Bearer ${authToken}` },
      });
      if (!r.ok) throw new Error("Failed");
      return r.json() as Promise<PreferenceItem[]>;
    },
    enabled: Boolean(authToken),
  });

  async function markRead(id: string) {
    await fetch(`${API_BASE}/notifications/${id}/read`, {
      method: "POST",
      headers: { Authorization: `Bearer ${authToken}` },
    });
    notifQuery.refetch();
  }

  async function togglePref(p: PreferenceItem) {
    await fetch(`${API_BASE}/notifications/preferences`, {
      method: "PUT",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`,
      },
      body: JSON.stringify({
        category: p.category,
        in_app_enabled: !p.in_app_enabled,
        push_enabled: p.push_enabled,
      }),
    });
    prefQuery.refetch();
  }

  if (!authToken) {
    return (
      <div className="rounded-xl border border-slate-200 bg-white p-6 text-sm">
        Please{" "}
        <Link href="/profile" className="font-semibold text-emerald-700 underline">
          sign in
        </Link>{" "}
        to view your notifications and category preferences.
      </div>
    );
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold text-[#0f2942]">Notifications & Preferences</h1>

      <section className="space-y-2">
        <h2 className="text-sm font-bold text-slate-800">In-App Notifications</h2>
        {notifQuery.data?.length === 0 && (
          <p className="text-sm text-slate-500">No notifications yet.</p>
        )}
        {notifQuery.data?.map((n) => (
          <div
            key={n.id}
            className={`flex items-start justify-between gap-4 rounded-lg border p-4 ${
              n.is_read ? "border-slate-200 bg-white" : "border-emerald-300 bg-emerald-50"
            }`}
          >
            <div>
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold">
                {n.category}
              </span>
              <div className="mt-1 font-semibold text-slate-900">{n.title}</div>
              <p className="text-sm text-slate-600">{n.body}</p>
              {n.link_url && (
                <Link href={n.link_url} className="mt-1 inline-block text-xs text-emerald-700 underline">
                  Open →
                </Link>
              )}
            </div>
            {!n.is_read && (
              <button
                onClick={() => markRead(n.id)}
                className="rounded border border-slate-300 bg-white px-2.5 py-1 text-xs"
              >
                Mark read
              </button>
            )}
          </div>
        ))}
      </section>

      <section className="rounded-xl border border-slate-200 bg-white p-4 space-y-2">
        <h2 className="text-sm font-bold text-slate-800">Notification Category Controls</h2>
        {prefQuery.data?.map((p) => (
          <div key={p.category} className="flex items-center justify-between border-b border-slate-100 py-2 text-xs">
            <span className="font-medium text-slate-800">{p.category}</span>
            <button
              onClick={() => togglePref(p)}
              className={`rounded px-3 py-1 font-semibold ${
                p.in_app_enabled
                  ? "bg-emerald-700 text-white"
                  : "bg-slate-200 text-slate-700"
              }`}
            >
              {p.in_app_enabled ? "Enabled" : "Disabled"}
            </button>
          </div>
        ))}
      </section>
    </div>
  );
}
