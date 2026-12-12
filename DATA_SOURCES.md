# Data Source Feasibility & Registry (`DATA_SOURCES.md`)

**Audit Date**: 2026-12-04  
**Pilot Geography**: India -> Uttar Pradesh -> Prayagraj (historically Allahabad)  
**Compliance Rule**: No CAPTCHA bypassing, no login/auth circumvention, no `robots.txt` violations, and no fabricated API endpoints or resource IDs.

## Operational Source States
- `DISCOVERED`: Candidate portal identified; not yet audited.
- `ACCESS_VERIFIED`: HTTP reachability, `robots.txt`, and page structure verified.
- `AUTOMATION_APPROVED`: Permitted for automated collection under rate-limit and domain allowlist controls.
- `ACTIVE`: Collector implemented, tested, and running on schedule.
- `DEGRADED`: Previously active, experiencing transient errors or layout drift.
- `MANUAL_IMPORT`: Automated crawling disallowed/gated (CAPTCHA, `robots.txt`, session/CSRF); supported via authorized CSV/Excel/PDF manual import.
- `BLOCKED`: Requires API key, formal permission, or inaccessible externally.
- `DISABLED`: Intentionally turned off via configuration.

---

## Phase 0 Audit Summary (Live Probe Results — 2026-12-04)

| Source ID | Source Name | Department | Official URL | Categories | Coverage | Access Method | API | Auth | Licensing / Reuse | Automation Restrictions | Pagination | Freshness / Freq | Last Fetch / Error | Status |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| `prayagraj_nic_geography` | District Prayagraj Geography Pages | District Administration, Prayagraj (NIC S3WaaS) | `https://prayagraj.nic.in/administrative-setup/` (+ `/development-block/`, `/villages/`, `/list-of-assembly-constituencies/`) | Geography (Tehsils, Blocks, Villages w/ Census codes, PC/AC) | Prayagraj District | `HTML_LIST` / `HTML_DETAIL` | None | None | Public Govt Portal | `robots.txt` HTTP 204 (unrestricted); rate-limit <= 0.5 rps | Sub-pages per tehsil (`karchhana`, etc.) | Static / Monthly | Audited 2026-12-04 (HTTP 200) | `AUTOMATION_APPROVED` |
| `prayagraj_nic_announcements` | District Prayagraj Announcements | District Administration, Prayagraj (NIC S3WaaS) | `https://prayagraj.nic.in/notice_category/announcements/` | Official Notices, Health/Education Orders, Reports | Prayagraj District | `HTML_LIST` + `PDF_DOCUMENT` | None | None | Public Govt Portal | `robots.txt` HTTP 204; PDFs on `cdn.s3waas.gov.in` | WordPress paged links | Active (Nov 2026 observed) / Every 12–24h | Audited 2026-12-04 (HTTP 200) | `AUTOMATION_APPROVED` |
| `prayagraj_nic_tenders` | District Prayagraj Active Tenders | District Administration, Prayagraj (NIC S3WaaS) | `https://prayagraj.nic.in/notice_category/tenders/` | Tenders | Prayagraj District | `HTML_LIST` + `PDF_DOCUMENT` | None | None | Public Govt Portal | `robots.txt` HTTP 204 | WordPress paged links | Event-driven / Every 12–24h | Audited 2026-12-04 (HTTP 200) | `AUTOMATION_APPROVED` |
| `prayagraj_nic_past_tenders` | District Prayagraj Past Tenders Archive | District Administration, Prayagraj (NIC S3WaaS) | `https://prayagraj.nic.in/past-notices/tenders/index.html/` | Historical Tenders | Prayagraj District | `HTML_LIST` + `PDF_DOCUMENT` | None | None | Public Govt Portal | `robots.txt` HTTP 204 | WordPress paged links | Archive (2025–2026) / Weekly | Audited 2026-12-04 (HTTP 200) | `AUTOMATION_APPROVED` |
| `prayagraj_nic_recruitment` | District Prayagraj Recruitment Notices | District Administration, Prayagraj | `https://prayagraj.nic.in/notice_category/recruitment/` | Recruitment Notices | Prayagraj District | `HTML_LIST` + `PDF_DOCUMENT` | None | None | Public Govt Portal | `robots.txt` HTTP 204 | WordPress paged links | Periodic / Daily | Audited 2026-12-04 (HTTP 200) | `AUTOMATION_APPROVED` |
| `pda_prayagraj` | Prayagraj Development Authority | Prayagraj Development Authority (PDA) | `https://www.pdaprayagraj.org/` (`projects.html`, tenders/news PDFs) | Urban Projects, Master Plan 2031, PDA Tenders | Prayagraj Urban Area | `HTML_LIST` + `PDF_DOCUMENT` | None | None | Public Authority Portal | `robots.txt` 404; no CAPTCHA observed; PDFs scanned (`Adobe Scan`, `Scan_*.pdf`) requiring OCR | Single-page lists | Active (Nov 2026 observed) / Daily | Audited 2026-12-04 (HTTP 200) | `ACCESS_VERIFIED` |
| `prayagraj_mc` | Prayagraj Municipal Corporation (Nagar Nigam) | Prayagraj Municipal Corporation | `https://www.prayagrajmc.up.gov.in/CitizenHome.html` | Urban Wards/Zones, Important Notices | Prayagraj City (ULB) | `HTML_LIST` + `HTML_DETAIL` | None | Citizen login for grievance/tax; info pages public | Public ULB Portal | `robots.txt` 404; uses JS query links (`SectionInformation.html?editForm&rowId=...`) | Form/Row ID pages | Active / Daily | Audited 2026-12-04 (HTTP 200) | `ACCESS_VERIFIED` |
| `lgd_portal` | Local Government Directory (LGD) | Ministry of Panchayati Raj, GoI | `https://lgdirectory.gov.in/` | Authoritative LGD Codes (States, Districts, Subdistricts, Blocks, GPs, Villages, ULBs, Wards) | All India | `MANUAL_UPLOAD` (CSV/Excel export) | Webservices require registration | OWASP CSRF + CAPTCHA on public downloads | GoI Public Directory | CAPTCHA & CSRF token gated web export; do NOT scrape | Session form | Continuously updated (live tx log 2026-12-04) / Monthly | Audited 2026-12-04 (HTTP 200; CAPTCHA/CSRF observed) | `MANUAL_IMPORT` |
| `ogd_india_api` | Open Government Data (OGD) Platform India | NIC / MeitY, GoI | `https://data.gov.in/apis` (`api.data.gov.in`) | LGD Catalog & Govt Datasets | All India | `REST_API` (with key) or `MANUAL_UPLOAD` | Yes (`api.data.gov.in`, requires key) | API Key required | GODL-India | `data.gov.in` `robots.txt` returns `User-agent: * Disallow: /` — web HTML scraping strictly forbidden | API `offset`/`limit` | Dataset-dependent / Weekly | Audited 2026-12-04 (`robots.txt` Disallow `/`) | `BLOCKED` (needs `OGD_DATA_GOV_API_KEY` or manual CSV) |
| `myscheme_gov` | myScheme Portal | MeitY / NeGD, GoI | `https://www.myscheme.gov.in/` | Central & State Government Schemes | All India & States (UP) | `HTML_LIST` / Sitemap | Internal Next.js data routes | None for public view | GoI Portal | `robots.txt` explicitly allows `/` and exposes `sitemap.xml` & `sitemap-0.xml` | Sitemap + Next.js routes | Active / Weekly | Audited 2026-12-04 (HTTP 200) | `ACCESS_VERIFIED` |
| `etender_up` | UP e-Procurement (NICGEP) | Govt of Uttar Pradesh / NIC | `https://etender.up.nic.in/nicgep/app` | State & District e-Tenders | Uttar Pradesh | `MANUAL_UPLOAD` | None public | Session + NICGEP notice/CAPTCHA gate | State Portal | Redirects to `/nicgep/app` Tapestry session; anti-automation gate | Session-bound | Real-time / Manual export | Audited 2026-12-04 (HTTP 200 notice gate) | `MANUAL_IMPORT` |
| `egramswaraj` | eGramSwaraj Portal | Ministry of Panchayati Raj, GoI | `https://egramswaraj.gov.in/` | Panchayat Action Plans, Financial Progress, Works | Rural India (GPs) | `MANUAL_UPLOAD` / Approved APIs | Pending audit of open APIs | CAPTCHA/login cues on main portal | GoI Portal | CAPTCHA present on interactive reports | Session form | Annual/Quarterly / Weekly | Audited 2026-12-04 (HTTP 200; CAPTCHA cues) | `MANUAL_IMPORT` |
| `panchayat_egramswaraj` | Ministry of Panchayati Raj eGramSwaraj Info | MoPR, GoI | `https://panchayat.gov.in/e-gramswaraj/` | Announcements & documentation | National | `HTML_DETAIL` | WordPress (`wp-json` cue) | None | GoI Portal | `robots.txt` allows everything except `/wp-admin/` | N/A | Static/Periodic | Audited 2026-12-04 (HTTP 200) | `DISCOVERED` |

### Additional Sources Queued for Investigation (Sprints 2–3)
- **MPLADS** (Member of Parliament Local Area Development Scheme — `mplads.gov.in` / OGD datasets)
- **MGNREGA** (`nrega.nic.in` — public GP work reports; audit CAPTCHA/terms first)
- **PMGSY** (`omms.nic.in` / OGD PMGSY datasets — rural road projects)
- **Panchayat Advancement Index (PAI)** (`pai.gov.in`)
- **UP State Departmental Portals** (PWD UP, Jal Nigam, Urban Development UP)

## Uttar Pradesh election and scheme extracts • 12 December 2026

- [ECI Gazette notification of 6 August 2025](https://egazette.gov.in/WriteReadData/2025/265404.pdf) supplies district and seat names in two languages. The English extraction groups some rows incorrectly across page boundaries. The Hindi grouping and [Mathura](https://mathura.nic.in/assembly-wise-polling-station-list-2026/), [Gorakhpur](https://gorakhpur.nic.in/constituencies/) and [Prayagraj](https://prayagraj.nic.in/list-of-assembly-constituencies/) district pages support the configured corrections for 84–85, 325–328 and 265.
- The ECI delimitation table supplies parliamentary codes, labels and constituent Assembly numbers. The ECI 2022 detailed results report supplies Assembly number, candidate serial, name, party abbreviation, general votes, postal votes and total votes. NOTA is excluded from profiles. This directory does not compute turnout or determine current officeholders. The source URLs are in configs/states/up_elections.yaml.
- [Department of Financial Services](https://financialservices.gov.in/schemes-and-services) supplies seven scheme titles. The Hindi display translations and navigation categories are local editorial labels. No eligibility or benefit claims were extracted.
