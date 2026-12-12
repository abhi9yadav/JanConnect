# Data Quality Framework & Metrics (`DATA_QUALITY.md`)

## 1. Quality Dimensions

Every record moving from Bronze -> Silver -> Gold is tracked across five independent dimensions:
1. **Source Provenance**: `OFFICIAL_SOURCE`, `DOCUMENT_CHECKED`, `CITIZEN_REPORTED`, `UNVERIFIED`, `DISPUTED`.
2. **Extraction Accuracy**: Deterministic parser confidence vs. optional OCR/LLM confidence; page/line evidence attached.
3. **Publication State**: `DRAFT`, `PENDING_REVIEW`, `APPROVED`, `PUBLISHED`, `REJECTED`, `RETRACTED`, `ARCHIVED`.
4. **Geographic Certainty**: `VERIFIED_EXACT`, `VERIFIED_PARENT_FALLBACK`, `AMBIGUOUS_NEEDS_REVIEW`, `UNRESOLVED`.
5. **Ground Reality Confirmation**: Kept strictly separate from official provenance via citizen observations.

## 2. Mandatory Quality Rules

- **No Silent Zeroes**: Missing sanctioned amounts, tender values, released amounts, or expenditures are stored as `NULL` and displayed as "Information not available".
- **No Stage Conflation**: Tender values never populate `actual_expenditure`; tender announcements never infer project `COMPLETED` status.
- **No Unverified Publishing**: Records with unresolved geography, ambiguous monetary units (e.g., lakh vs. crore ambiguity), or extraction confidence below threshold are routed to `review_tasks`.
- **Idempotency & Deduplication**: Content SHA-256 checksums prevent duplicate Bronze documents; normalized source keys + fuzzy title/location/date checks detect duplicate Silver/Gold candidates.
- **Stale Data Warnings**: Each source exposes `last_successful_fetch_at` and `expected_frequency_hours`; expired/degraded sources display stale-data warnings rather than hiding historical records.

## 3. Pilot Baseline (Sprint 4 Release Gate Observed)

| Metric | Observed Value | Notes |
|---|---:|---|
| Audited Candidate Sources | 12 registered (13 investigated) | See `DATA_SOURCES.md` |
| Active Live Collectors | 6 | `prayagraj_nic_announcements`, `prayagraj_nic_tenders`, `prayagraj_nic_past_tenders`, `prayagraj_nic_recruitment`, `pda_prayagraj`, `prayagraj_mc` |
| Immutable Bronze Raw Documents | 10 | SHA-256 deduplicated in `raw_documents` & `data/raw_bronze/` |
| Silver Extracted Records Processed | 83 | 34 `GOVERNMENT_NOTICE`, 49 `TENDER` (0 duplicates on re-run) |
| Canonical Records Collected | 93 | 12 `DevelopmentProject`, 34 `GovernmentNotice`, 47 `Tender` |
| Published Gold Records | 87 | 8 `DevelopmentProject`, 32 `GovernmentNotice`, 47 `Tender` (100% source attribution) |
| Pending Review Queue Tasks | 6 | `OCR_PENDING` on scanned PDA tender PDFs (held out of Gold until verified) |
| Published Schemes | 0 | Coverage gap documented (`myscheme.gov.in` lacks public scheme-slug sitemap; manual CSV/Excel import ready) |
| Imported Prayagraj Entities (Live Portal) | 3,194 | 1 District, 8 Tehsils, 23 Blocks, 3 PCs, 12 ACs, 3,145 Villages (+ Country/State) |
| Imported Geographic Relationships | 6,373 | 3,178 `ADMINISTRATIVE_PARENT`, 3,180 `CONTAINED_IN`, 15 `ELECTORAL_OVERLAP` |
| Auto-Created Verified Communities | 3,184 | 0 duplicates created on second idempotent run |
| Known Geography Gaps | Gram Panchayats, ULB Wards (pending import), Polygons | `prayagrajmc.up.gov.in` Zone/Ward/Mohalla parser implemented; LGD CSV export still pending (`BLK-003`) |
