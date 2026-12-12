export type Seat = {
  id: string; code: string; name: string; name_hi: string | null;
  district_key: string; district_name: string; district_hi: string | null;
  community_id: string | null; parliament: { name: string; code: string };
  source: { url: string }; mapping_url: string;
};
type Evidence = { source_url: string; as_of: string };
export type Member = Evidence & { name: string; party: string | null };
export type Candidate = {
  id: string; name: string; party: string | null; votes: number | null;
  assembly_code: string | null; kind: string; register_id: string; year: number;
  source_url: string;
  affidavit?: Evidence & { education: string | null; assets: string | null;
    liabilities: string | null; cases: number | null } | null;
};
export type Directory = {
  items: Seat[]; candidates: Candidate[]; members?: Record<string, Member>;
};

export function searchSeats(rows: Seat[], district: string, text: string) {
  const q = text.trim().toLowerCase().replace(/[०-९]/g, d => String(d.charCodeAt(0) - 2406));
  return rows.filter(s => (!district || s.district_key === district) &&
    (!q || s.code === q || [s.name, s.name_hi, s.district_name, s.district_hi]
      .some(n => n?.toLowerCase().includes(q))));
}

export function ballots(rows: Candidate[], code: string) {
  const groups = new Map<string, Candidate[]>();
  for (const row of rows) {
    if (row.kind !== "ASSEMBLY_RESULT" || row.assembly_code !== code) continue;
    const key = row.year + "/" + row.register_id;
    if (!groups.has(key)) groups.set(key, []);
    groups.get(key)!.push(row);
  }
  return [...groups.values()].sort((a,b) => b[0].year - a[0].year);
}

export function toggle(ids: string[], id: string) {
  if (ids.includes(id)) return ids.filter(i => i !== id);
  return ids.length < 3 ? [...ids, id] : ids;
}

export function shareCard(s: Seat, hi: boolean, origin?: string) {
  const link = origin && /^https:\/\/[a-z0-9.-]+\/?$/i.test(origin)
    ? origin.replace(/\/$/, "") + "/elections/" + encodeURIComponent(s.district_key) + "/seat/" + encodeURIComponent(s.code)
    : s.source.url;
  return [
    "*JanConnect  ·  " + (hi ? "उत्तर प्रदेश" : "Uttar Pradesh") + "*",
    (hi ? "विधानसभा" : "Assembly") + " " + s.code + " · " + (hi && s.name_hi || s.name),
    (hi ? "ज़िला · " : "District · ") + (hi && s.district_hi || s.district_name),
    (hi ? "लोकसभा · " : "Lok Sabha · ") + s.parliament.name,
    link,
  ].join("\n");
}
