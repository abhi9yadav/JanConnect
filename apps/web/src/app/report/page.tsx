"use client";

import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { API_BASE, GeoEntity, publicGet } from "@/lib/api";

export default function CitizenReportPage() {
  const { authToken, followedAreas } = useAppContext();
  const [entityId, setEntityId] = useState("");
  const [title, setTitle] = useState("");
  const [description, setDescription] = useState("");
  const [obsDate, setObsDate] = useState(new Date().toISOString().slice(0, 10));
  const [file, setFile] = useState<File | null>(null);
  const [msg, setMsg] = useState("");

  const districtsQuery = useQuery({
    queryKey: ["districts"],
    queryFn: () => publicGet<GeoEntity[]>("/geography/districts"),
  });

  const areaOptions = followedAreas.length > 0 ? followedAreas : districtsQuery.data || [];

  async function submitReport(e: React.FormEvent) {
    e.preventDefault();
    if (!authToken) {
      setMsg("Please sign in on the Profile page before submitting a report.");
      return;
    }
    const targetEntity = entityId || areaOptions[0]?.id;
    if (!targetEntity) {
      setMsg("Please select an area.");
      return;
    }
    const form = new FormData();
    form.append("entity_id", targetEntity);
    form.append("title", title);
    form.append("description", description);
    form.append("observation_date", obsDate);
    if (file) form.append("attachment", file);

    const r = await fetch(`${API_BASE}/citizen-reports`, {
      method: "POST",
      headers: { Authorization: `Bearer ${authToken}` },
      body: form,
    });
    if (r.ok) {
      setTitle("");
      setDescription("");
      setFile(null);
      setMsg("Report submitted to review queue with CITIZEN_REPORTED label.");
    } else {
      setMsg(`Submission error: ${await r.text()}`);
    }
  }

  return (
    <div className="max-w-2xl space-y-5">
      <h1 className="text-xl font-bold text-[#0f2942]">Ground Reality Observation</h1>
      <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
        Citizen observations are labeled <strong>CITIZEN_REPORTED</strong> and never overwrite
        official government records. Do not photograph private individuals or expose personal IDs.
      </div>

      {msg && (
        <div className="rounded border border-emerald-200 bg-emerald-50 p-3 text-xs text-emerald-900">
          {msg}
        </div>
      )}

      <form onSubmit={submitReport} className="space-y-4 rounded-xl border border-slate-200 bg-white p-5">
        <div>
          <label className="block text-xs font-medium text-slate-700">Area</label>
          <select
            value={entityId || areaOptions[0]?.id || ""}
            onChange={(e) => setEntityId(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          >
            {areaOptions.map((a) => (
              <option key={a.id} value={a.id}>
                {a.name_en} ({a.entity_type})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700">Observation Date</label>
          <input
            type="date"
            required
            value={obsDate}
            onChange={(e) => setObsDate(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700">Observation Title</label>
          <input
            required
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700">Details</label>
          <textarea
            required
            rows={4}
            value={description}
            onChange={(e) => setDescription(e.target.value)}
            className="mt-1 w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
          />
        </div>

        <div>
          <label className="block text-xs font-medium text-slate-700">
            Optional Photo / Evidence (.jpg, .png, .webp, .pdf; max 5MB)
          </label>
          <input
            type="file"
            accept=".jpg,.jpeg,.png,.webp,.pdf"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="mt-1 block w-full text-sm"
          />
        </div>

        <button
          type="submit"
          className="rounded-lg bg-emerald-700 px-5 py-2.5 text-sm font-semibold text-white"
        >
          Submit Observation
        </button>
      </form>
    </div>
  );
}
