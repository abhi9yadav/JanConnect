"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { useQuery } from "@tanstack/react-query";
import { useAppContext } from "@/components/Providers";
import { GeoEntity, ProjectItem, publicGet } from "@/lib/api";

interface AreaRel {
  id: string;
  name_en: string;
  name_hi: string | null;
  entity_type: string;
  relationship_type: string;
}

interface DashboardPayload {
  entity: GeoEntity;
  relationships: {
    parents: AreaRel[];
    children: AreaRel[];
    children_total: number;
    electoral_overlaps: AreaRel[];
  };
  counts: {
    published_projects: number;
    published_notices: number;
    published_schemes: number;
  };
  data_coverage: {
    last_successful_sync_utc: string | null;
    expenditure_scope_note: string;
  };
}

export default function AreaDashboardPage() {
  const { areaId } = useParams<{ areaId: string }>();
  const { lang, t, followArea, unfollowArea, isFollowed } = useAppContext();

  const dashQuery = useQuery({
    queryKey: ["area-dash", areaId],
    queryFn: () => publicGet<DashboardPayload>(`/geography/${areaId}/dashboard`),
  });

  const projectsQuery = useQuery({
    queryKey: ["area-projects", areaId],
    queryFn: () => publicGet<ProjectItem[]>(`/projects?area_id=${areaId}&limit=20`),
  });

  if (dashQuery.isLoading) return <p className="text-sm text-slate-500">Loading area...</p>;
  if (dashQuery.isError || !dashQuery.data) {
    return <p className="text-sm text-red-700">Area not found.</p>;
  }

  const { entity, relationships, counts, data_coverage } = dashQuery.data;
  const active = isFollowed(entity.id);

  return (
    <div className="space-y-6">
      <section className="rounded-xl border border-slate-200 bg-white p-5">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="rounded bg-[#0f2942] px-2 py-0.5 text-xs font-semibold text-white">
              {entity.entity_type}
            </span>
            <h1 className="mt-2 text-2xl font-bold text-[#0f2942]">
              {entity.name_en} {entity.name_hi ? `(${entity.name_hi})` : ""}
            </h1>
            <p className="mt-1 text-xs text-slate-500">
              Source: {entity.source_reference}
              {entity.external_code ? ` • Code: ${entity.external_code}` : ""}
            </p>
          </div>
          <button
            onClick={() => (active ? unfollowArea(entity.id) : followArea(entity))}
            className={`rounded-lg px-4 py-2 text-sm font-semibold ${
              active
                ? "border border-emerald-700 bg-emerald-50 text-emerald-900"
                : "bg-emerald-700 text-white hover:bg-emerald-800"
            }`}
          >
            {active ? t.following : t.followArea}
          </button>
        </div>

        <div className="mt-4 grid grid-cols-3 gap-3">
          <div className="rounded-lg bg-slate-50 p-3">
            <div className="text-xs text-slate-500">{t.navProjects}</div>
            <div className="text-xl font-bold text-slate-900">{counts.published_projects}</div>
          </div>
          <div className="rounded-lg bg-slate-50 p-3">
            <div className="text-xs text-slate-500">{t.navNotices}</div>
            <div className="text-xl font-bold text-slate-900">{counts.published_notices}</div>
          </div>
          <div className="rounded-lg bg-slate-50 p-3">
            <div className="text-xs text-slate-500">{t.navSchemes}</div>
            <div className="text-xl font-bold text-slate-900">{counts.published_schemes}</div>
          </div>
        </div>

        <div className="mt-4 rounded-lg border border-amber-200 bg-amber-50 p-3 text-xs text-amber-950">
          {t.areaExpenditureDisclaimer} | Last data sync:{" "}
          <span className="font-mono">{data_coverage.last_successful_sync_utc || "N/A"}</span>
        </div>
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h2 className="text-sm font-bold text-slate-800">Parent & Overlapping Regions</h2>
          <div className="mt-2 flex flex-wrap gap-2">
            {[...relationships.parents, ...relationships.electoral_overlaps].map((rel) => (
              <Link
                key={`${rel.id}-${rel.relationship_type}`}
                href={`/area/${rel.id}`}
                className="rounded border border-slate-200 px-2.5 py-1 text-xs hover:bg-slate-50"
              >
                {lang === "hi" && rel.name_hi ? rel.name_hi : rel.name_en} ({rel.entity_type})
              </Link>
            ))}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-4">
          <h2 className="text-sm font-bold text-slate-800">
            Sub-Regions ({relationships.children_total})
          </h2>
          <div className="mt-2 flex max-h-40 flex-wrap gap-1.5 overflow-y-auto">
            {relationships.children.map((rel) => (
              <Link
                key={`${rel.id}-${rel.relationship_type}`}
                href={`/area/${rel.id}`}
                className="rounded bg-slate-100 px-2 py-1 text-xs hover:bg-emerald-50"
              >
                {rel.name_en}
              </Link>
            ))}
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="text-lg font-bold text-[#0f2942]">{t.navProjects}</h2>
        {projectsQuery.data?.length === 0 && (
          <p className="text-sm text-slate-500">No published projects mapped to this area yet.</p>
        )}
        <div className="space-y-3">
          {projectsQuery.data?.map((p) => (
            <Link
              key={p.id}
              href={`/projects/${p.id}`}
              className="block rounded-lg border border-slate-200 bg-white p-4 hover:border-emerald-600"
            >
              <div className="text-xs font-semibold text-emerald-800">
                {p.category} • {p.official_status}
              </div>
              <div className="mt-1 font-semibold text-slate-900">{p.project_name}</div>
            </Link>
          ))}
        </div>
      </section>
    </div>
  );
}
