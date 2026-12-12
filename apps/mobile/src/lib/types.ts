export type Lang = "hi" | "en";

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

export interface FollowedArea {
  id: string;
  name_en: string;
  name_hi: string | null;
  entity_type: string;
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

export interface SourceRef {
  source_key?: string;
  source_url?: string;
  raw_document_id?: string;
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
  source_references: SourceRef[];
  updated_at: string;
  locations?: Array<{
    entity_id: string;
    name_en: string;
    name_hi: string | null;
    entity_type: string;
    certainty: string;
  }>;
}

export interface TimelineEvent {
  id: string;
  event_type: string;
  event_date: string | null;
  title: string;
  description: string | null;
  provenance_label: string;
  source_url: string | null;
}

export interface NoticeItem {
  id: string;
  notice_type: string;
  title: string;
  title_hi: string | null;
  description: string | null;
  department: string | null;
  published_date: string | null;
  expiry_date: string | null;
  is_archived: boolean;
  source_url: string | null;
  attachment_urls: string[] | null;
}

export interface TenderItem {
  id: string;
  project_id: string | null;
  nit_number: string | null;
  title: string;
  department: string | null;
  estimated_value_inr: string | null;
  published_date: string | null;
  closing_date: string | null;
  status: string;
  source_url: string | null;
  attachment_urls: string[] | null;
}

export interface SchemeItem {
  id: string;
  name: string;
  name_hi: string | null;
  department: string | null;
  category: string;
  summary: string | null;
  summary_hi?: string | null;
  benefits_text?: string | null;
  required_documents?: string[] | null;
  application_process?: string | null;
  official_application_url: string | null;
  effective_from?: string | null;
  effective_to?: string | null;
  last_reviewed_at: string | null;
  source_references: SourceRef[];
  eligibility_rules?: Array<{ rule_key: string; description: string }>;
  disclaimer?: string;
}

export interface AreaDashboard {
  entity: GeoEntity;
  counts: {
    published_projects: number;
    published_notices: number;
    published_schemes: number;
  };
  parent_entities?: GeoEntity[];
  child_entities?: GeoEntity[];
  electoral_overlaps?: GeoEntity[];
  expenditure_summary?: {
    total_actual_expenditure_inr: string | null;
    note: string;
  };
}

export interface CommunityItem {
  id: string;
  entity_id: string;
  slug: string;
  name_en: string;
  name_hi: string | null;
  community_type: string;
  description: string | null;
  member_count?: number;
  post_count?: number;
}

export interface CommunityPost {
  id: string;
  community_id: string;
  post_type: "DISCUSSION" | "QUESTION" | "ANNOUNCEMENT";
  title: string;
  body: string;
  linked_project_id: string | null;
  author_name: string;
  comments_count: number;
  reactions_count: number;
  created_at: string;
}

export interface PostComment {
  id: string;
  post_id: string;
  parent_comment_id: string | null;
  author_name: string;
  body: string;
  created_at: string;
}

export interface PollItem {
  id: string;
  question: string;
  options: string[];
  vote_counts: number[];
  total_votes: number;
}

export interface CitizenReportItem {
  id: string;
  project_id: string | null;
  entity_id: string;
  title: string;
  description: string;
  observation_date: string;
  provenance_label: string;
  review_status: string;
}

export interface DemandItem {
  id: string;
  entity_id: string;
  category: string;
  title: string;
  description: string;
  support_count: number;
  status: string;
  created_at: string;
}

export interface DemandsResponse {
  disclaimer: string;
  official_grievance_portal: string;
  items: DemandItem[];
}

export interface NotificationItem {
  id: string;
  category: string;
  title: string;
  body: string;
  link_url: string | null;
  is_read: boolean;
  created_at: string;
}

export interface AskCitation {
  record_type: string;
  id: string;
  title: string;
  status: string;
  document_date: string | null;
  geographic_scope: string;
  last_updated: string | null;
  source_url: string | null;
  href: string;
}

export interface AskAIResponse {
  grounded: boolean;
  language: string;
  answer: string;
  uncertainty_note: string | null;
  ai_mode: string;
  citations: AskCitation[];
}

export interface SearchResponse {
  query: string;
  geography: Array<{ id: string; name_en: string; name_hi: string | null; entity_type: string }>;
  projects: Array<{ id: string; project_name: string; category: string }>;
  notices: Array<{ id: string; title: string; notice_type: string }>;
  tenders: Array<{ id: string; title: string; nit_number: string | null }>;
  schemes: Array<{ id: string; name: string; category: string }>;
}

export interface AnalyticsSummary {
  geography_entities: number;
  communities: number;
  published_projects: number;
  published_notices: number;
  published_tenders: number;
  published_schemes: number;
  area_follows_count: number;
  community_posts_count: number;
  public_demands_count: number;
  published_citizen_reports_count: number;
}
