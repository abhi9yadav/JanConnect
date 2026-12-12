# Security, Privacy, and Compliance Architecture (SECURITY.md)

## 1. Threat Model & Core Controls

### Data Collection (JanData Engine)
- **SSRF Protection**: Every collector URL is validated against an explicit domain allowlist (`data_sources` + `JANDATA_ALLOWED_DOMAINS`) and resolved IP addresses are checked to reject loopback (`127.0.0.0/8`, `::1`), private RFC1918 (`10.0.0.0/8`, `172.16.0.0/12`, `192.168.0.0/16`), link-local (`169.254.0.0/16`), and multicast ranges before making outbound requests. Redirects are re-validated.
- **Access & Anti-Bot Compliance**: Collectors never bypass CAPTCHAs, authentication walls, or `robots.txt` disallow rules.
- **Untrusted Document Handling**: External HTML, PDFs, CSVs, and Excel files are parsed in strict data-only pipelines. When optional LLM extraction is enabled, raw text is delimited as untrusted input with schema validation to mitigate prompt injection.
- **Evidence Integrity**: Raw documents are checksummed (SHA-256) and never overwritten silently.

### Application & API (Backend)
- **Authentication & Passwords**: Argon2/PBKDF2-SHA256 password hashing (no plaintext storage), signed HTTP-only session/JWT tokens with expiration and rotation.
- **RBAC (Least Privilege)**: Roles `CITIZEN`, `CONTRIBUTOR`, `COMMUNITY_MODERATOR`, `DATA_REVIEWER`, `DISTRICT_ADMIN`, `SUPER_ADMIN`. All `/api/v1/admin/*` routes require explicit admin/reviewer role checks.
- **Injection & XSS**: Parameterized SQLAlchemy queries only; Pydantic input validation; HTML sanitization/escaping on citizen content; strict CSP headers on frontend.
- **Upload Security**: Enforce MIME allowlist, extension check, max file size, filename sanitization, EXIF metadata stripping for citizen photos (privacy protection), and pluggable malware scan hook (ClamAV-ready).
- **Rate Limiting**: Redis-backed rate limiting on auth, search, posts, comments, citizen reports, and admin triggers.
- **Audit Logging**: Immutable `audit_logs` for every review approval, rejection, correction, retraction, role change, and moderation action.

## 2. Privacy & Civic Safeguards

- **Minimal PII**: Do not collect Aadhaar numbers, bank account details, or unnecessary sensitive personal information.
- **Citizen Report Privacy**: Citizen photos and descriptions undergo PII scrubbing/review warnings against photographing private individuals or personal IDs.
- **Political Neutrality**: No candidate rankings, voter profiling, political persuasion, or political ads in MVP.
- **Account Controls**: Account deletion/anonymization and configurable data retention policies.

## 3. Legal & Regulatory Review Checklist (Required Before Public Launch)

Qualified Indian legal counsel must review before public deployment:
1. **Digital Personal Data Protection Act (DPDPA), 2023**: Consent notices (English & Hindi), purpose limitation, data fiduciary obligations, grievance officer contact, and user erasure workflows.
2. **Information Technology Act, 2000 & IT (Intermediary Guidelines and Digital Media Ethics Code) Rules, 2021**: Safe harbor obligations for user-generated content (Digital Chaupal), grievance redressal officer, takedown SLAs, and traceability/notice rules.
3. **Copyright & Government Open Data Licensing**: Compliance with National Data Sharing and Accessibility Policy (NDSAP) / Government Open Data License – India (GODL) for OGD datasets and attribution requirements for district/departmental notices.
4. **Advertising Standards (when monetization flags are enabled later)**: ASCI guidelines and mandatory disclosure labels for sponsored listings/ads.
