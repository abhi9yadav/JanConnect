# JanConnect Implementation Roadmap

## Product A: JanData Engine (Sprints 1–4)
- [x] **Sprint 1 — Foundation and Feasibility**: Monorepo structure, Phase 0 live source audit (`DATA_SOURCES.md`), Docker Compose + PostGIS migrations, source registry, district config CLI, and idempotent Prayagraj geography importer (`3,194` entities, `3,184` communities).
- [x] **Sprint 2 — Data Collection**: `BaseCollector` framework, immutable Bronze storage, S3WaaS district notices & archive collectors, PDA & Municipal Corporation collectors (`6` active live sources, `83` deduplicated Silver records).
- [x] **Sprint 3 — Data Processing**: PyMuPDF parser + OCR adapter, INR currency/FY/category normalizers, geography mention resolver, deduplication engine, canonical `DevelopmentProject` + `ProjectEvent` timeline, and optional provider-independent AI extractor.
- [x] **Sprint 4 — Verification and Administration (Release Gate)**: RBAC auth, Review Queue (`approve`/`reject`/`correct`/`merge`/`retract`), CSV/Excel/PDF manual import + rollback, Gold REST APIs (`87` published Prayagraj records), and Next.js Admin Dashboard (`apps/admin/`).

## Product B: JanConnect Application (Sprints 5–8)
- [x] **Sprint 5 — JanConnect Core**: Next.js 15 PWA (`apps/web/`) with Hindi-first + English switching, manual onboarding, Area Dashboards, Home Feed, Project Tracker + Public Development Ledger, Notices, Tenders, Schemes, Leaflet Map, Search, and Legal pages.
- [x] **Sprint 6 — Community (Digital Chaupal)**: Citizen registration, account deletion, followed locations, bookmarks, Digital Chaupal posts/comments/reactions/polls, Ground Reality Citizen Reports, Public Demand Board, PII scrubbing, and Moderation Queue.
- [x] **Sprint 7 — Intelligence and Growth**: In-app notifications & preferences, source-grounded AI Jan Sahayak (`/api/v1/ai/ask`, `/ask-ai`), shareable summaries, privacy-conscious analytics, and feature-flagged monetization (`FEATURE_ADS_ENABLED=false`).
- [x] **Sprint 8 — Production Readiness**: Celery Beat scheduler, structured JSON logging, `/health/ready`, stale-data warnings, GitHub Actions CI, SHA-256 backup/restore utility, security/rate-limit tests, and deployment runbook (`docs/DEPLOYMENT.md`).
