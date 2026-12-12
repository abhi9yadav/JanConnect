"use client";

import dynamic from "next/dynamic";
import Link from "next/link";
import { useAppContext } from "@/components/Providers";

const MapClient = dynamic(
  () => import("@/components/MapClient").then((mod) => mod.MapClient),
  { ssr: false, loading: () => <p className="text-sm text-slate-500">Loading map...</p> }
);

export default function MapPage() {
  const { lang, t } = useAppContext();

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h1 className="text-xl font-bold text-[#0f2942]">{t.navMap}</h1>
          <p className="text-xs text-slate-600">
            {lang === "hi"
              ? "जिला व तहसील स्तर का भौगोलिक दृश्य। आधिकारिक सीमा बहुभुज (polygons) उपलब्ध होने पर जोड़े जाएँगे।"
              : "District & Tehsil civic overview. Official polygon boundaries are added only when verified GIS datasets are imported."}
          </p>
        </div>
        <Link href="/explore" className="text-sm font-semibold text-emerald-700 underline">
          {t.navExplore} →
        </Link>
      </div>
      <MapClient />
    </div>
  );
}
