# Architectural & Technical Decisions Log (DECISIONS.md)

## ADR-001: Monorepo Layout & Modular Monolith
- **Date**: 2026-12-04
- **Status**: Accepted
- **Context**: The MVP requires tight coordination between backend APIs, data ingestion pipelines, shared contracts, and two frontend apps (`web`, `admin`) without premature microservice overhead.
- **Decision**: Organize under `janconnect/` as a modular monolith (`backend/app/modules/*` for domain boundaries) with separate worker processes (`jandata/workers/`, `jandata/scheduler/`) sharing PostgreSQL/PostGIS, Redis, and MinIO.
- **Consequences**: Low operational complexity (`docker compose up --build`), clear domain separation, and straightforward extraction later if needed.

## ADR-002: Dual Non-Hierarchical Geography Graph
- **Date**: 2026-12-04
- **Status**: Accepted
- **Context**: Indian rural administration (State -> District -> Tehsil -> Block -> Gram Panchayat -> Village), urban administration (ULB -> Zone -> Ward -> Locality), and electoral boundaries (Parliamentary -> Assembly) overlap non-hierarchically and change over time.
- **Decision**: Model all places as `geographic_entities` with explicit typed `geographic_relationships` (`ADMINISTRATIVE_PARENT`, `CONTAINED_IN`, `ELECTORAL_OVERLAP`, `PARTIALLY_CONTAINED_IN`, `SERVED_BY`, `PREVIOUS_VERSION`), `geographic_aliases` (English, Hindi, historical names like Allahabad/Prayagraj), `external_identifiers` (LGD, ECI), and optional `geographic_boundaries` (PostGIS).
- **Consequences**: Avoids brittle single-tree foreign keys and supports accurate multi-community mapping.

## ADR-003: Exact Monetary Types & Nullable Unknowns
- **Date**: 2026-12-04
- **Status**: Accepted
- **Context**: Civic financial data often has missing fields, tender estimates distinct from actual expenditure, and multi-stage updates.
- **Decision**: Store all monetary fields as `NUMERIC(18, 2)` in INR, keep unavailable fields strictly `NULL` (never `0`), and separate `sanctioned_amount`, `tender_value`, `awarded_contract_amount`, `released_amount`, and `actual_expenditure`.
- **Consequences**: Eliminates floating-point drift and prevents misleading "₹0" displays.

## ADR-004: Bronze / Silver / Gold Data Layering
- **Date**: 2026-12-04
- **Status**: Accepted
- **Context**: Official notices and PDFs can be amended, retracted, or misparsed; citizens and reviewers need verifiable provenance.
- **Decision**: Preserve immutable raw artifacts in Bronze (`raw_documents` + S3/MinIO with SHA-256), store parsed/normalized records in Silver (`extracted_records`, `extraction_evidence`, `review_tasks`), and expose only approved/published records in Gold (`development_projects`, `government_notices`, `tenders`, `government_schemes`).
- **Consequences**: Full auditability and safe re-processing when parsers improve.

## ADR-005: Respectful Collection & Mandatory Manual Fallback
- **Date**: 2026-12-04
- **Status**: Accepted
- **Context**: Phase 0 audit revealed that some portals (e.g., `data.gov.in` HTML via `robots.txt Disallow: /`, `lgdirectory.gov.in` web export forms with CAPTCHA, `etender.up.nic.in` NICGEP CAPTCHA) cannot be crawled automatically without API keys or manual export.
- **Decision**: Strictly honor `robots.txt`, CAPTCHAs, and auth boundaries. Mark such sources `MANUAL_IMPORT` or `BLOCKED` until official API keys/permissions are granted, and support authorized CSV/Excel/PDF import pipelines alongside live permitted HTML collectors (`prayagraj.nic.in` S3WaaS portals).
- **Consequences**: Zero policy/access violations and uninterrupted MVP progress.

## ADR-006: SQLite/PostgreSQL Dual-Mode Compatibility in Core Models (Test Ergonomics) vs Production PostGIS
- **Date**: 2026-12-04
- **Status**: Accepted
- **Context**: Production uses PostgreSQL 16 + PostGIS (`pg_trgm`, full-text `tsvector`, `GEOGRAPHY`/`GEOMETRY`, `UUID`, `JSONB`), while local developer/CI environments without a running Docker daemon still need fast unit/integration tests.
- **Decision**: Define canonical PostgreSQL/PostGIS types and Alembic migrations targeting PostgreSQL + PostGIS, while keeping Python ORM model type adapters (`UUID`, `JSONB`, optional geometry WKT fallback) compatible with an in-memory/file test database where appropriate, and running full PostGIS integration tests whenever Docker PostgreSQL is up.
- **Consequences**: Fast deterministic test feedback even when Docker Desktop is offline, with full PostgreSQL/PostGIS fidelity in migrations and Compose.

## 2026-12-12 - District electoral evidence
Extend JanData and FastAPI using existing geography tables. Keep the previous pilot intact. Pin reviewed district table extracts by checksum, separate district overlap from parliamentary containment, and scope new seat identifiers by country and state. Keep public frontend expansion behind the release gate.

## 2026-12-12 - Election centre
Keep the Next.js shell and server-render district, seat and candidate pages. Compare records within one historical parliamentary register. Preserve source spelling and leave unsupported fields unavailable. Use BeautifulSoup with the standard HTML parser for all four collectors to remove the compiled lxml dependency.

## 2026-12-12 • Statewide election coverage
Keep assembly and parliamentary evidence independent. Reuse existing scoped geographic IDs, add district overlap edges and preserve the earlier parliamentary register separately. Validate serial uniqueness and general plus postal vote totals. Scope comparison to one contest. Use account-owned status events in the audit log for citizen issues and leave official status untouched. Share links only on user action.

## 2026-12-12 - Mobile election evidence
Use the district API and verified seat directory. Keep results in source API name order. Scale vote bars to the largest observed count without inferring turnout. Separate dated member extracts and candidate disclosures from historical results. Use exact decimal strings in JSON evidence and preserve missing values. Share formatted text with a configured public HTTPS origin or the assembly source.

## 2026-12-12 - Phase 5 civic participation
Reuse existing geographic, reaction, moderation and audit records for scoped activity and author timelines. Separate photo review from report publication. Re-encode images and strip metadata before storage. Show symptoms of possible spam and misleading content to moderators. Never infer a government resolution or label a claim false from heuristics. Push is opt-in, independent of inbox preferences and uses generic text.
