# Development Progress Log (`PROGRESS.md`)

## Sprint 1 — Foundation and Feasibility
**Status**: Completed (with environment blocker `BLK-001` documented for Docker daemon)

### Completed
- [x] Created `janconnect/` monorepo structure (`apps/`, `backend/`, `jandata/`, `configs/`, `packages/`, `data/`, `infrastructure/`, `scripts/`, `docs/`).
- [x] Conducted live Phase 0 feasibility audit of 13 Prayagraj & national portals (`DATA_SOURCES.md` & `docs/SPRINT1_AUDIT_REPORT.md`).
- [x] Created core documentation suite (`README.md`, `AGENTS.md`, `ROADMAP.md`, `PROGRESS.md`, `ARCHITECTURE.md`, `DATA_SOURCES.md`, `DATA_QUALITY.md`, `DECISIONS.md`, `SECURITY.md`, `BLOCKERS.md`, `.env.example`).
- [x] Configured `docker-compose.yml` (PostgreSQL + PostGIS, Redis, MinIO, FastAPI backend, Celery worker & beat scheduler) and validated syntax via `docker compose config`.
- [x] Implemented full SQLAlchemy 2.0 relational schema (Geography, Ingestion Bronze/Silver, Civic Gold, Verification/Audit, JanConnect Community) with `NUMERIC(18,2)` INR amounts and UTC timestamps.
- [x] Generated and verified Alembic migrations (`66ea6302df2b_initial_schema` + `7c3a9f10b214_postgres_postgis_fts_indexes`), including upgrade/downgrade roundtrip and PostgreSQL PostGIS/pg_trgm/FTS offline DDL generation.
- [x] Implemented configuration-driven district onboarding (`configs/districts/prayagraj.yaml`), source registry sync (`configs/sources/prayagraj_sources.yaml`), SSRF URL allowlist guard (`jandata/security/url_guard.py`), LGD CSV importer, and NIC district portal geography importer.
- [x] Verified live Prayagraj geography import (`--live-portal --include-villages`) importing 3,194 entities (1 District, 8 Tehsils, 23 Blocks, 3 Parliamentary Constituencies, 12 Assembly Constituencies, 3,145 Census-coded Villages, plus Country & State), 6,373 non-hierarchical relationships, and 3,184 communities, with 0 duplicates on re-run.
- [x] Implemented Sprint 1 FastAPI endpoints (`/health`, `/api/v1/geography/*`, `/api/v1/sources`) and passed all 7 automated pytest suites (`backend/tests` & `jandata/tests`).

## Sprint 2 — Data Collection
**Status**: Completed

### Completed
- [x] Implemented immutable Bronze storage backend (`jandata/storage/bronze.py`) supporting S3/MinIO + local object store fallback, SHA-256 deduplication, ETag/Last-Modified tracking, and `raw_documents` persistence.
- [x] Implemented `BaseCollector` framework (`jandata/collectors/base/collector.py`) with `discover`, `fetch`, `parse`, `normalize`, `validate`, SSRF guard, configurable rate limiting, bounded retries with exponential backoff, dry-run mode, and `SKIPPED` handling for non-automated sources.
- [x] Implemented `S3WaaSNoticeCollector` (`jandata/collectors/district/s3waas_notices.py`) with WordPress/`aria-label="Next page"` pagination for announcements, active tenders, past tenders archive, and recruitment notices.
- [x] Implemented `PDAPrayagrajCollector` (`jandata/collectors/municipality/pda_prayagraj.py`) and `PrayagrajMCCollector` + ward parser (`jandata/collectors/municipality/prayagraj_mc.py`).
- [x] Implemented ingestion runner (`jandata/pipelines/runner.py`) with per-source error isolation, `IngestionJob`/`IngestionRun`/`IngestionCheckpoint`/`NormalizationError` tracking, CLI (`jandata ingest run|runs`), and inspection APIs (`/api/v1/admin/ingestion-runs`, `/api/v1/admin/raw-documents`, `/api/v1/admin/extracted-records`).
- [x] Verified live collection across 6 official Prayagraj sources: 10 immutable Bronze documents and 83 deduplicated Silver records (`34` `GOVERNMENT_NOTICE`, `49` `TENDER`), with zero duplicate records on repeated runs.
- [x] Passed all 10 automated pytest suites (`10 passed in 19.96s`).

## Sprint 3 — Data Processing
**Status**: Completed

### Completed
- [x] Implemented PDF text extraction using `pymupdf` (`jandata/parsers/pdf_parser.py`) with page-level text attribution and pluggable `OCRAdapter` / `NullOCRAdapter` (`ocr_pending` flagging for scanned PDFs).
- [x] Implemented Silver normalizers (`jandata/normalizers/money.py`, `civic_fields.py`) for exact `Decimal` INR parsing (lakhs, crores, rupees), strict separation of sanctioned vs. tender vs. released vs. expenditure amounts, financial year normalization, Hindi/English category classification, and strict status rules (never inferring `COMPLETED` from tenders).
- [x] Implemented `GeographyMentionResolver` (`jandata/geolocation/resolver.py`) resolving English, Hindi, and historical aliases against the 3,194 imported Prayagraj entities, with ambiguity flagging (`AMBIGUOUS_NEEDS_REVIEW`) and parent district fallback (`VERIFIED_PARENT_FALLBACK`).
- [x] Implemented deduplication engine (`jandata/deduplication/engine.py`) and Silver-to-Canonical processor (`jandata/pipelines/processor.py`) linking `DevelopmentProject`, `ProjectEvent`, `ProjectLocation`, `ProjectFinancialRecord`, `ProjectSource`, `GovernmentNotice`, `Tender`, `DataConflict`, and `ReviewTask`.
- [x] Implemented optional provider-independent AI extractor (`jandata/extractors/ai_extractor.py`) with `DisabledLLMClient` default, `OpenAICompatibleLLMClient`, `<UNTRUSTED_DOCUMENT_DATA>` prompt-injection delimiters, schema validation, and anti-hallucination post-guards.
- [x] Processed 83 live staged Prayagraj records via `python -m jandata.cli ingest process --district prayagraj`: created `34` notices, `47` tenders, `12` canonical development projects (`TENDER_ANNOUNCED`), and `6` `OCR_PENDING` review tasks for scanned PDA tenders.
- [x] Passed all 14 automated pytest suites (`14 passed in 20.32s`).

## Sprint 4 — Verification, Administration & JanData Engine Release Gate
**Status**: Completed (Environment note: live Docker PostGIS awaits Docker Desktop startup per `BLK-001`; all migrations, APIs, Admin UI, and SQLite dev DB verified end-to-end)

### Completed
- [x] Implemented RBAC authentication (`backend/app/modules/authentication/security.py`, `backend/app/api/v1/auth.py`) with `scrypt` password hashing, `HS256` JWTs, role guards (`DATA_REVIEWER`, `DISTRICT_ADMIN`, `SUPER_ADMIN`, etc.), and `jandata.cli admin create-user`.
- [x] Implemented Review Queue, Verification, RecordVersion, and immutable `AuditLog` APIs (`backend/app/api/v1/admin.py`): `overview`, `data-quality`, `sources` CRUD/run, `review-queue`, `approve`, `reject`, `correct`, `merge`, `publish-staged`, `retract`, `history`, and `raw-documents/{id}/preview`.
- [x] Implemented Manual Import pipeline (`jandata/pipelines/manual_import.py`) supporting `.csv`, `.xlsx`, and `.pdf` uploads with schema validation preview, duplicate detection, confirmation, and rollback.
- [x] Implemented Gold Published Civic APIs (`backend/app/api/v1/civic.py`, `geography.py`): `/projects`, `/projects/{id}/timeline`, `/projects/{id}/sources`, `/notices`, `/tenders`, `/schemes`, `/schemes/eligibility`, `/search`, and `/geography/{id}/dashboard` (with recursive descendant-area resolution and strict `PUBLISHED`-only isolation).
- [x] Built Next.js 15 + TypeScript + Tailwind CSS Admin Dashboard (`apps/admin/`) with Overview, Source Manager, Review Queue, Data Explorer, and Manual Import screens (`npm run build` verified cleanly) + `infrastructure/Dockerfile.admin` & `docker-compose.yml` service.
- [x] Published clean official Prayagraj records via Reviewer API: **`87` Gold records published** (`8` projects, `32` notices, `47` tenders) with **100% source attribution**, while `6` `OCR_PENDING` PDA records remain safely in the Review Queue.
- [x] Passed all 15 automated pytest suites (`15 passed in 21.90s`).

### JanData Engine Release Gate Checklist (Section 17)
- [x] Prayagraj geography imported from verified official portal (`3,194` entities, `6,373` relationships, `3,184` communities)
- [x] 6 independent official source adapters active with real records (`prayagraj.nic.in` x4, `pdaprayagraj.org`, `prayagrajmc.up.gov.in`)
- [x] Immutable Bronze raw storage (`10` documents) + deduplication (`0` duplicates on re-run) + failure isolation verified
- [x] Internal Admin Review Dashboard (`apps/admin/`) built and verified
- [x] Gold REST APIs serving `87` published official records with 100% source attribution
- [x] Automated test suite passing (`15/15`)
- [ ] Local Docker PostgreSQL/PostGIS running (`BLK-001`: requires Docker Desktop daemon to be started on host; Compose & PostGIS migrations verified)
- **Coverage Gap Note**: `0` schemes published yet (target 20–50 pending authorized scheme dataset / `myScheme` API access); manual CSV/Excel scheme import is operational.

## Sprint 5 — Product B: JanConnect Core Frontend
**Status**: Completed

### Completed
- [x] Added backend `/api/v1/feed`, `/api/v1/geography/entities`, and enriched `/api/v1/geography/{id}/dashboard` with parent/child/electoral-overlap relationships (`backend/app/api/v1/civic.py`, `geography.py`).
- [x] Scaffolded `apps/web/` with Next.js 15 App Router, TypeScript, Tailwind CSS, TanStack Query, Leaflet map, Hindi-first (`hi`) + English (`en`) switching, non-government civic disclosure, and PWA manifest + service worker (`public/manifest.webmanifest`, `public/sw.js`).
- [x] Implemented all Sprint 5 citizen routes: `/`, `/onboarding`, `/feed`, `/explore`, `/area/[areaId]`, `/projects`, `/projects/[projectId]` (Public Development Ledger & "Information not available" for null financials), `/notices`, `/tenders`, `/schemes`, `/schemes/[schemeId]`, `/map`, `/search`, `/about`, `/privacy`, and `/terms`.
- [x] Added `infrastructure/Dockerfile.web` and `web` service in `docker-compose.yml` (`COMPOSE_VALID`).
- [x] Verified `apps/web` production build (`Compiled successfully in 9.9s`, 16/16 static/dynamic routes) and passed all 16 backend/pipeline pytest suites (`16 passed in 23.23s`).

## Sprint 6 — Digital Chaupal & Citizen Participation
**Status**: Completed

### Completed
- [x] Implemented citizen registration (`POST /api/v1/auth/register`), account anonymization/deletion (`DELETE /api/v1/auth/me`), followed-area management (`/users/me/locations`), bookmarks (`/bookmarks`), and sliding-window rate limiting (`backend/app/core/rate_limit.py`).
- [x] Implemented Digital Chaupal Communities API (`backend/app/api/v1/communities.py`): directory, join/leave, posts, nested comments, reactions, polls + single-vote enforcement, and abuse reporting.
- [x] Implemented Citizen Ground Reality Reports & Public Demand Board APIs (`backend/app/api/v1/participation.py`) + PII scrubbing & upload magic-byte/size validation (`backend/app/modules/moderation/service.py`) + RBAC moderation resolution endpoints (`/api/v1/moderation/*`).
- [x] Built Sprint 6 citizen frontend routes in `apps/web/`: `/profile`, `/community`, `/community/[communityId]`, `/community/[communityId]/discussion`, `/demands`, `/report`, `/bookmarks`.
- [x] Verified `apps/web` production build (`Compiled successfully in 6.8s`, 21/21 routes) and passed all 17 pytest suites (`17 passed in 24.15s`, including `test_api_sprint6_community.py`).

## Sprint 7 — Intelligence and Growth
**Status**: Completed

### Completed
- [x] Implemented in-app notifications & per-category notification preferences (`backend/app/api/v1/notifications.py`) with automatic triggers on community replies (`COMMUNITY_REPLY`) and new published area projects (`NEW_DEVELOPMENT_RECORD`).
- [x] Implemented source-grounded **AI Jan Sahayak** (`backend/app/api/v1/ai_sahayak.py`, `POST /api/v1/ai/ask`) retrieving strictly from published Gold records, supporting Hindi & English, attaching document dates, geographic scope, source links, uncertainty notes, and explicit unavailable fallback.
- [x] Implemented shareable summaries (`/api/v1/share/projects/{id}`, `/api/v1/share/areas/{id}`), privacy-conscious aggregate analytics (`/api/v1/analytics/summary`), and feature-flagged monetization endpoint (`/api/v1/monetization/slots`, disabled by default).
- [x] Built `/notifications` and `/ask-ai` frontend pages in `apps/web/`.
- [x] Verified `apps/web` production build (`Compiled successfully in 5.3s`, 23/23 routes) and passed all 18 pytest suites (`18 passed in 24.66s`).

## Sprint 8 — Production Readiness
**Status**: Completed (Environment blocker `BLK-001` remains open for host Docker Desktop daemon)

### Completed
- [x] Implemented Celery Beat scheduled ingestion tasks (`jandata/scheduler/tasks.py`, `jandata/workers/celery_app.py`), structured JSON logging (`backend/app/core/logging.py`), `/health/ready` database readiness endpoint, and source freshness/stale-data warnings (`backend/app/api/v1/sources.py`).
- [x] Added GitHub Actions CI workflow (`.github/workflows/ci.yml`), automated database backup/restore tool with SHA-256 verification (`scripts/backup_db.py`, `scripts/backup_db.sh`), and deployment runbook (`docs/DEPLOYMENT.md`).
- [x] Implemented Sprint 8 security, SQLi resilience, rate-limiting (`429`), freshness, Celery Beat, and backup/restore tests (`backend/tests/test_sprint8_readiness.py`).
- [x] Verified full `apps/admin` & `apps/web` production builds, `docker compose config`, live backup/restore, and full `pytest` suite.

## Mobile App — JanConnect Android & iOS (`apps/mobile/`)
**Status**: Completed (TypeScript & Android Metro/Hermes bundle verified)

### Completed
- [x] Scaffolded Expo SDK 58 + Expo Router TypeScript mobile app in `apps/mobile/` (`app.json`, `package.json`, `README.md`).
- [x] Implemented bilingual Hindi-first (`hi`) / English (`en`) state, secure JWT storage (`expo-secure-store` + AsyncStorage fallback), area follow sync, and configurable API base URL (`apps/mobile/src/context/AppContext.tsx`, `src/lib/api.ts`, `src/lib/i18n.ts`).
- [x] Implemented core tabs (`(tabs)/index.tsx`, `explore.tsx`, `chaupal.tsx`, `ask-ai.tsx`, `profile.tsx`) and full civic/participation stack routes (`projects`, `notices`, `tenders`, `schemes`, `area`, `community`, `demands`, `report`, `notifications`, `bookmarks`, `search`, `about`).
- [x] Added Expo Web localhost CORS origins (`http://localhost:8081`, `http://127.0.0.1:8081`) in `backend/app/main.py`.
- [x] Verified `npx tsc --noEmit` (`0` errors), `npx expo-doctor` (`20/20 checks passed`), and `npx expo export --platform android` Hermes bundle (`1302 modules`).

## 2026-12-12 - Deoria Phase 1
Imported seven assembly seats and three parliamentary seats into a separate SQLite pilot. Rerun created no duplicates. Added a source-backed constituency directory and seven passing tests. The wider run had 20 passes, one failure and four collection errors. See docs/IMPLEMENTATION_STATUS.md for reproduction and remaining work.

## 2026-12-12 - Deoria Phase 2
Added the bilingual election directory, seven seat views, links to civic dashboards and ECI voter services, historical profiles and comparison. Imported seven 2024 PC 66 records with zero additions on repeat. All 31 tests passed in process, including the JanData release gate. TypeScript, Next.js production build and nine React render checks passed. Browser and live HTTP verification are outstanding. See docs/IMPLEMENTATION_STATUS.md.

## 2026-12-12 - Phase 3 statewide public pilot
Imported 403 assembly seats, 75 district groupings, 80 parliamentary seats, 4,442 historical Assembly candidate rows and seven national scheme listings. The original seven Deoria parliamentary profiles remain separate. Repeat import added zero entities and zero results. Added per-seat community access, issue timelines, survey validation, JanAI search, source links, WhatsApp sharing and sitemap support. Passed all 32 in-process tests and the Next.js production build. Checked 75 district API responses and rendered the directory, all 403 seat views and 75 profiles. See docs/IMPLEMENTATION_STATUS.md for startup and outstanding live checks.

## 2026-12-12 - Phase 4 mobile assembly
Home and Explore open the bilingual assembly directory, seat dashboard, community and civic links, candidate vote chart, disclosures and same-contest comparison. Added user-initiated WhatsApp and system text sharing. TypeScript and Android Expo export passed. The in-process district API sweep and mobile logic checks covered 75 districts, 403 seats and 4,442 historical rows. Two new profile ingestion tests passed using a short Windows pytest base directory. See docs/IMPLEMENTATION_STATUS.md for data operations and limitations.

## 2026-12-12 - Phase 5 community and issues
Added mobile area-linked issue views, seven-day trending, support, private timelines, similarity checks, moderated photo pairs, flag handling and a moderator queue. Added inbox review alerts and optional Expo push registration and delivery for reviews and replies. The full backend and JanData test suite passed in process with a Windows polling event loop, including a mocked push service. TypeScript and the Expo Go Android export passed. Verified SQLite migration upgrade and downgrade on an isolated database. See BLK-012 for remaining native-device checks.
