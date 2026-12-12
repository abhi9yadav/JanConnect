export const API_BASE = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000/api/v1";

export async function publicGet<T>(path: string): Promise<T> {
  const resp = await fetch(`${API_BASE}${path}`, { cache: "no-store" });
  if (!resp.ok) {
    throw new Error(`Request failed (${resp.status})`);
  }
  return resp.json() as Promise<T>;
}

export interface GeoEntity {
  id: string;
  canonical_key: string;
  entity_type: string;
  name_en: string;
  name_hi: string | null;
  external_authority: string;
  external_code: string | null;
  lgd_code: string | null;
  source_reference: string;
  verification_status: string;
}

export interface FeedItem {
  id: string;
  item_type: "PROJECT" | "NOTICE" | "TENDER" | "SCHEME";
  origin: string;
  title: string;
  title_hi: string | null;
  summary: string | null;
  category: string;
  department: string | null;
  status: string;
  date: string;
  source_url: string | null;
  href: string;
}

export interface ProjectItem {
  id: string;
  external_project_reference: string | null;
  project_name: string;
  project_name_hi: string | null;
  description: string | null;
  category: string;
  department: string | null;
  implementing_agency: string | null;
  financial_year: string | null;
  funding_scheme: string | null;
  sanctioned_amount: string | null;
  tender_value: string | null;
  awarded_contract_amount: string | null;
  released_amount: string | null;
  actual_expenditure: string | null;
  official_status: string;
  physical_progress_percent: number | null;
  provenance_label: string;
  verification_status: string;
  source_references: Array<{ source_key?: string; source_url?: string; raw_document_id?: string }>;
  updated_at: string;
  locations?: Array<{
    entity_id: string;
    name_en: string;
    name_hi: string | null;
    entity_type: string;
    certainty: string;
  }>;
}
