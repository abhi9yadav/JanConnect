import type { MetadataRoute } from "next";
import { publicGet } from "@/lib/api";
import type { Seat } from "./elections/ElectionDesk";

export const dynamic = "force-dynamic";

export default async function sitemap():Promise<MetadataRoute.Sitemap> {
  const origin = process.env.NEXT_PUBLIC_SITE_URL;
  if (!origin) return [];
  const seats = await publicGet<Seat[]>("/assembly-index");
  const paths = new Set(["/", "/elections", "/schemes"]);
  for (const seat of seats) {
    const district = "/elections/" + seat.district_key;
    paths.add(district);
    paths.add(district + "/seat/" + seat.code);
  }
  return Array.from(paths,url=>({url:new URL(url,origin).toString()}));
}
