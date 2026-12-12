import { cache } from "react";
import { notFound } from "next/navigation";
import { API_BASE, type GeoEntity } from "@/lib/api";
import ElectionDesk, { type Directory, type Seat } from "../ElectionDesk";

type Params = { params: Promise<{ path?: string[] }> };
export const dynamic = "force-dynamic";

async function read<T>(endpoint: string): Promise<T> {
  const res = await fetch((process.env.JANCONNECT_API_URL || API_BASE) + endpoint,
    { cache: "no-store", signal: AbortSignal.timeout(6000) });
  if (!res.ok) throw new Error("Directory unavailable");
  return res.json();
}

const load = cache(async (key: string) => {
  const [district, section, id, extra] = key.split("/");
  if (extra || (section && !["seat", "candidate"].includes(section)) ||
      (section && !id) || (district && !/^[a-z0-9_]+$/.test(district))) notFound();
  const districts = await read<GeoEntity[]>("/geography/districts");
  const area = district ? districts.find(d => d.canonical_key === "district:" + district)
    : undefined;
  if (district && !area) notFound();
  const data = area ? await read<Directory>("/elections?district=" + encodeURIComponent(area.canonical_key.slice(9))) :
    {district:"", items: await read<Seat[]>("/assembly-index"), candidates:[]};
  const seat = section === "seat" ? data?.items.find(s => s.code === id) : undefined;
  const profile = section === "candidate" ? data?.candidates.find(c => c.id === id) : undefined;
  if (section && !seat && !profile) notFound();
  return { districts, area, data, seat, profile };
});

export async function generateMetadata({ params }: Params) {
  const key = (await params).path?.join("/") || "";
  const { area, seat, profile } = await load(key);
  const subject = profile ? profile.name + (profile.assembly_code ? " · Assembly " : " · Lok Sabha ") + profile.year :
    seat ? seat.name + " · Assembly " + seat.code : area?.name_en || "Election centre";
  const path = "/elections" + (key ? "/" + key : "");
  const origin = process.env.NEXT_PUBLIC_SITE_URL;
  return { ...(origin ? {alternates:{canonical:new URL(path,origin)},openGraph:{title:subject+" | JanConnect",url:new URL(path,origin)}} : {}), title: subject + " | JanConnect", description:
    subject + " — विधानसभा क्षेत्र, ऐतिहासिक चुनाव रिकॉर्ड और मतदाता सेवाएँ। Constituencies, historical records and official voter services." };
}

export default async function Elections({ params }: Params) {
  const key = (await params).path?.join("/") || "";
  return <ElectionDesk key={key} {...await load(key)} />;
}
