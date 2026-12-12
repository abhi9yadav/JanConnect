"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { API_BASE, GeoEntity, publicGet } from "@/lib/api";

interface DemandsPayload {
  disclaimer: string;
  official_grievance_portal: string;
  items: Array<{
    id: string;
    entity_id: string;
    category: string;
    title: string;
    description: string;
    support_count: number;
    status: string;
  }>;
}

export default function DemandsPage() {
  const { authToken, followedAreas } = useAppContext();
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [category, setCategory] = useState("ROADS");
  const [entityId, setEntityId] = useState("");
  const [msg, setMsg] = useState("");

  const districtsQuery = useQuery({
    queryKey: ["districts"],
    queryFn: () => publicGet<GeoEntity[]>("/geography/districts"),
  });

  const demandsQuery = useQuery({
    queryKey: ["demands"],
    queryFn: () => publicGet<DemandsPayload>("/demands"),
  });

  const areaOptions = followedAreas.length > 0 ? followedAreas : districtsQuery.data || [];

  async function submitDemand(e: React.FormEvent) {
    e.preventDefault();
    if (!authToken) {
      setMsg("Please sign in on the Profile page to propose a demand.");
      return;
    }
    const targetEntity = entityId || areaOptions[0]?.id;
    if (!targetEntity) {
      setMsg("Select a target area.");
      return;
    }
    const r = await fetch(`${API_BASE}/demands`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${authToken}`,
      },
      body: JSON.stringify({ entity_id: targetEntity, category, title, description }),
    });
    if (r.ok) {
      setTitle("");
      setDescription("");
      demandsQuery.refetch();
      setMsg("Public demand added.");
    }
  }

  async function supportDemand(id: string) {
    if (!authToken) {
      setMsg("Please sign in on the Profile page to support a demand.");
      return;
    }
    const r = await fetch(`${API_BASE}/demands/${id}/support`, {
      method: "POST",
      headers: { Authorization: `Bearer ${authToken}` },
    });
    if (r.ok) demandsQuery.refetch();
  }

  return (
    <div className="space-y-6">
      <h1 className="text-xl font-bold text-[#0f2942]">Public Demand Board</h1>

      {demandsQuery.data && (
        <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
          {demandsQuery.data.disclaimer}{" "}
          <a
            href={demandsQuery.data.official_grievance_portal}
            target="_blank"
            rel="noreferrer"
            className="font-semibold underline"
          >
            Official UP JanSunwai Grievance Portal ↗
          </a>
        </div>
      )}

      {msg && (
        <div className="rounded border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          {msg}
        </div>
      )}

      <form onSubmit={submitDemand} className="space-y-3 rounded-xl border border-slate-200 bg-white p-4">
        <h2 className="text-sm font-bold text-slate-900">Propose a Local Improvement</h2>
        <div className="grid gap-3 md:grid-cols-2">
          <select
            value={entityId || areaOptions[0]?.id || ""}
            onChange={(e) => setEntityId(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {areaOptions.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name_en} ({a.entity_type})
              </option>
            ))}
          </select>
          <select
            value={category}
            onChange={(e) => setCategory(e.target.value)}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="ROADS">Roads</option>
            <option value="WATER">Drinking Water</option>
            <option value="EDUCATION">School / Library</option>
            <option value="HEALTHCARE">Healthcare</option>
            <option value="ELECTRICITY">Street Lighting</option>
            <option value="PUBLIC_TRANSPORTATION">Public Transport</option>
          </select>
        </div>
        <input
          required
          value={title}
          onChange={(e) => setTitle(e.target.value)}
          placeholder="Demand title (e.g., Street lights near Phaphamau crossing)..."
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <textarea
          required
          rows={3}
          value={description}
          onChange={(e) => setDescription(e.target.value)}
          placeholder="Describe location and community need..."
          className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
        />
        <button
          type="submit"
          className="rounded-lg bg-emerald-700 px-4 py-2 text-sm font-semibold text-white"
        >
          Submit Public Demand
        </button>
      </form>

      <div className="space-y-3">
        {demandsQuery.data?.items.map((d) => (
          <article
            key={d.id}
            className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-slate-200 bg-white p-4"
          >
            <div className="max-w-2xl">
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold">
                {d.category}
              </span>
              <h3 className="mt-1 font-semibold text-slate-900">{d.title}</h3>
              <p className="text-sm text-slate-600">{d.description}</p>
            </div>
            <button
              onClick={() => supportDemand(d.id)}
              className="rounded-lg border border-emerald-700 px-4 py-2 text-xs font-semibold text-emerald-900 hover:bg-emerald-50"
            >
              Support ({d.support_count})
            </button>
          </article>
        ))}
      </div>
    </div>
  );
}
