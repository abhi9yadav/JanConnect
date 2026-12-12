# Sprint 1 — Phase 0 Feasibility & Foundation Report

**Date**: 2026-12-04  
**Pilot District**: Prayagraj (Uttar Pradesh, India)

## 1. Phase 0 Source Audit Summary

All 18 URLs listed in Section 7 were probed directly using HTTPX with a transparent research User-Agent and zero anti-bot evasion:

- **Automation-Approved (5 NIC S3WaaS Prayagraj endpoints)**:
  - `https://prayagraj.nic.in/administrative-setup/` (HTTP 200, 8 tehsils -> blocks table)
  - `https://prayagraj.nic.in/development-block/` (HTTP 200, 23 development blocks -> tehsil table)
  - `https://prayagraj.nic.in/villages/` + per-tehsil pages e.g. `/karchhana/` (HTTP 200, Census 2011 village codes & names)
  - `https://prayagraj.nic.in/list-of-assembly-constituencies/` (HTTP 200, Parliamentary & Assembly Constituencies)
  - `https://prayagraj.nic.in/notice_category/announcements/`, `/notice_category/tenders/`, `/past-notices/tenders/index.html/`, `/notice_category/recruitment/` (HTTP 200, structured notice tables with `cdn.s3waas.gov.in` PDF attachments)
- **Access-Verified (Pending Sprint 2/3 OCR & Parser Integration)**:
  - `https://www.pdaprayagraj.org/` (HTTP 200, projects & scanned tender PDFs)
  - `https://www.prayagrajmc.up.gov.in/CitizenHome.html` (HTTP 200, zone/ward & notice pages)
  - `https://www.myscheme.gov.in/` (HTTP 200, `robots.txt Allow: /` with `sitemap.xml`)
- **Manual Import / Blocked (Compliance Enforced)**:
  - `https://lgdirectory.gov.in/` — OWASP CSRF & CAPTCHA-gated exports (`MANUAL_IMPORT`)
  - `https://data.gov.in/` — `robots.txt` returns `User-agent: * Disallow: /`; API requires `OGD_DATA_GOV_API_KEY` (`BLOCKED`)
  - `https://etender.up.nic.in/nicgep/app` — Tapestry session & notice/CAPTCHA gate (`MANUAL_IMPORT`)
  - `https://egramswaraj.gov.in/` — CAPTCHA cues on reports (`MANUAL_IMPORT`)

## 2. Database & Migrations

- 41 relational tables defined under `backend/app/models/` covering Geography, Ingestion (Bronze/Silver), Civic Data (Gold), Verification/Audit, and JanConnect Community models.
- Exact `NUMERIC(18, 2)` monetary types and UTC timestamps throughout.
- Initial Alembic schema (`66ea6302df2b`) + PostgreSQL PostGIS/pg_trgm/FTS index migration (`7c3a9f10b214`) verified via `alembic upgrade head` (SQLite) and `alembic upgrade head --sql` (PostgreSQL).
