# JanConnect • Deoria pilot

## Phase 1 • 12 December 2026

**Completed locally.** The district onboarding command loads the matching registry by district key. The reviewed table adapter reads a pipe-delimited file, validates its SHA-256, row sequence, count and constituency names, and preserves the extract through Bronze storage. The enabled flag controls automatic collection. The manual adapter runs only during explicit onboarding. No crawler or API key is needed.

**Evidence.** The seven rows in [the source extract](../data/imports/deoria_assembly.psv) come from the [district assembly table](https://deoria.nic.in/assembly-constituency/) as rendered on 12 December 2026. The page lists 11 April 2018 as its update date. The extract preserves the table text, not the full HTML. [The district enumeration page](https://deoria.nic.in/enumeration-form-details-2025/) supplies the search alias Deoria for Deoria Sadar. The mapping is a dated reference. Confirm current delimitation before any election launch.

**Schema and API.** Existing SQLAlchemy tables cover data sources, source configurations, raw documents, geographic entities, relationships, aliases and external identifiers. The electoral keys include country, state, seat type and number. Assembly seats link to parliamentary seats through CONTAINED_IN. Both types link to districts through ELECTORAL_OVERLAP. No boundary polygons, LGD identifiers or village mappings were inferred. The original pilot database is separate. No new migration is needed.

GET /api/v1/constituencies?district=deoria returns district and items. Each item contains id, code, name, parliament and source metadata. The endpoint requires verified active entities linked to the same evidence and omits private storage paths. Unknown district keys return an empty list. Only reviewed table imports are currently supported. The existing admin CSV, Excel and PDF upload and review routes remain separate from this geography workflow.

## Run from the repository root in PowerShell

Use Python 3.12 in a virtual environment with network access for dependency installation.

```powershell
python -m pip install -r requirements.txt
$env:DATABASE_URL = "sqlite:///data/deoria_pilot.db"
$env:S3_ENDPOINT_URL = ""
python -m jandata.cli district onboard --config configs/districts/deoria.yaml --dry-run
python -m jandata.cli district onboard --config configs/districts/deoria.yaml
python -m pytest jandata/tests/test_assembly.py backend/tests/test_constituencies.py
python -m uvicorn backend.app.main:app --port 8000
```

Open [the directory](http://127.0.0.1:8000/api/v1/constituencies?district=deoria) or [OpenAPI](http://127.0.0.1:8000/docs). A fresh import creates 13 entities and 19 relationships. A repeat creates zero additional entities and relationships. Dry runs can initialize empty tables.


## Phase 2 • Election centre

Run the onboarding command above again for installations created in Phase 1. The command imports a second reviewed source. Keep the API running and open another PowerShell window in the repository root.

```powershell
Set-Location apps/web
npm.cmd ci
$env:JANCONNECT_API_URL = "http://127.0.0.1:8000/api/v1"
$env:NEXT_PUBLIC_API_URL = $env:JANCONNECT_API_URL
npm.cmd run dev
```

Open [Elections](http://localhost:3000/elections/deoria) or [assembly seat 337](http://localhost:3000/elections/deoria/seat/337). Production builds use npm.cmd run build followed by npm.cmd start. No external API credential is required for the reviewed file imports.

- **Implemented** — Hindi and English directory, seat number and name search, area following, links to area dashboards and ECI services, source dates, server-rendered profiles with metadata, copy-link controls and side-by-side comparison. Choose two or three entries in one register to see the comparison. The table scrolls horizontally on small screens.
- **Evidence** — the [official expenditure register](https://deoria.nic.in/lok-sabha-ge-2024-candidate-expenditure/) for Lok Sabha 2024 PC 66 lists seven names and parties. Only the first three columns of the Candidate Schedule table were captured. The reviewed pipe-delimited extract is hashed and stored in Bronze. Each published ExtractedRecord links to its RawDocument. No affidavit fields, spending totals, nominations, vote counts, outcomes or upcoming polling dates were inferred. Only assembly seats 337–339 link to this register. A retracted entry stays hidden on repeat import.
- **API** — GET /api/v1/elections?district=deoria returns verified seat mappings and published register entries. GET /api/v1/candidates/{id}?district=deoria returns a single historical entry. IDs identify election records within this database. Profiles are available at /elections/{district}/candidate/{id}.
- **Validation** — the JanData release-gate test passed after moving four HTML collectors to BeautifulSoup with the Python HTML parser. The pilot returned HTTP 200 through FastAPI TestClient. The production build, TypeScript check and React static rendering of the directory, seven seat views and a profile using these responses passed. Windows socket initialization stalled, so the tests used a temporary in-process polling loop. Browser URL restrictions prevented visual checks. Live HTTP, mobile interactions, live collector refreshes and PostgreSQL remain unverified.
- **Remaining** — verify current constituency boundaries and Hindi aliases, obtain additional registers and affidavits, source historical turnout and current representative records, and validate upcoming announcements before publishing them. Check mobile and desktop interaction, including comparison and clipboard behavior. Overlapping district snapshots still require manual reconciliation.

## Phase 3 • Uttar Pradesh

The existing SQLite pilot now contains the statewide directory. The database filename stays unchanged so existing accounts, follows and historical links survive. No new schema migration is required. The public route is [the statewide election centre](http://localhost:3000/elections). Try [Behat](http://localhost:3000/elections/saharanpur/seat/1), [Deoria](http://localhost:3000/elections/deoria/seat/337) and [Duddhi](http://localhost:3000/elections/sonbhadra/seat/403).

### Local launch

Use the repository root and an environment with dependencies from requirements.txt. On a new database, run district onboarding first if you want the additional 2024 parliamentary register. A standalone state import is sufficient for all 403 assembly seats. Do not run the old district bootstrap after a standalone state import without reconciling its older snapshot.

```powershell
$env:DATABASE_URL="sqlite:///data/deoria_pilot.db"
$env:S3_ENDPOINT_URL=""
# For a fresh combined installation only
python -m jandata.cli district onboard --config configs/districts/deoria.yaml
python -m jandata.pipelines.state_elections --config configs/states/up_elections.yaml --dry-run
python -m jandata.pipelines.state_elections --config configs/states/up_elections.yaml
python -m uvicorn backend.app.main:app --port 8000
```

For the populated database, set the two environment variables and start Uvicorn directly. In another PowerShell terminal run the web app.

```powershell
Set-Location apps/web
$env:JANCONNECT_API_URL="http://127.0.0.1:8000/api/v1"
$env:NEXT_PUBLIC_API_URL=$env:JANCONNECT_API_URL
$env:NEXT_PUBLIC_SITE_URL="http://localhost:3000"
npm.cmd run dev
```

Use the public HTTPS origin for NEXT_PUBLIC_SITE_URL before a public build. The sitemap is empty until an origin is configured. Set NEXT_PUBLIC_API_URL to a browser-accessible API, update the API CORS allowlist for deployment and set production secrets. No external AI key or WhatsApp token is needed.

### What the pages do

- GET /api/v1/assembly-index supplies a bilingual search directory. District and seat pages show relationships, evidence, links to the existing civic dashboard, the community and historical results. Candidate comparison allows two or three records from a single seat and election. WhatsApp opens the user's share flow. The application sends no messages automatically.
- Local posts, replies, polls and reporting use the existing account and moderation services. One account can change its poll selection. Login is required to participate. Authors see their private moderation timeline through GET /api/v1/citizen-reports/mine?entity_id=UUID and can update published observations via POST /api/v1/citizen-reports/{id}/progress?status=RESOLVED, IMPROVING or STILL_OPEN. These updates have no effect on official project status.
- JanAI uses deterministic retrieval and citations. It handles geographic lookups, published civic records, grievance guidance and national scheme discovery. Seven Department of Financial Services entries have English and Hindi labels and a source link. The catalogue does not infer eligibility, current enrollment or amounts.

### Evidence and remaining checks

The state configuration pins SHA-256 hashes of local pipe-delimited extracts. The retained evidence is the imported extract, not the original PDF binary. Validate any replacement against the original publications before changing hashes. A dry run checks the extract structure and totals without publishing records. The previous result snapshot remains in Bronze. A reviewed additive revision restores three omitted rows. Changes to prior values require reconciliation.

The in-process API sweep covered 75 districts and 403 seats with 4,442 historical 2022 Assembly rows and seven separate 2024 parliamentary register entries. The directory, all seat views and 75 profiles rendered with those responses. The production Next.js build passed. Live network, browser interaction, mobile visual inspection and PostgreSQL checks remain open. Names are drawn from extracted tables and can contain OCR or spelling variants. One party field is unavailable. No current candidature, official resolution, government endorsement, turnout or unverified financial value is implied.

## Phase 4 mobile
Run .\scripts\start-phone.ps1 from PowerShell and choose Home or Explore > UP Assembly. Test both languages, district selection, numeric search, follow, results, details and two/three candidate comparison. Check that WhatsApp opens a draft, then cancel. EXPO_PUBLIC_SITE_URL may be set before starting Expo to the deployed HTTPS web origin. Without it the formatted text links to the source. No public deployment is assumed.

### Reviewed profile imports
Use a reviewed UTF-8 CSV extract per official URL and supply the independently reviewed SHA-256 of that extract. This command writes to DATABASE_URL. Verify that the intended UP database has the historical results before importing. Each row requires a dated source, with as_of in YYYY-MM-DD. Only use official, authorized records. The digest verifies file integrity, not factual accuracy. Bronze retains the CSV extract, not a copy of the original website.

    python -m jandata.pipelines.assembly_profiles MLA members.csv <official-https-url> <reviewed-sha256>
    python -m jandata.pipelines.assembly_profiles AFFIDAVIT disclosures.csv <official-https-url> <reviewed-sha256>

MLA header is code,as_of,name,party. AFFIDAVIT header is code,as_of,reference,name,education,assets,liabilities,cases. Use the assembly number without padding and the published ASSEMBLY_RESULT external_reference and matching name from extracted_records. Blank optional values stay unknown, INR needs two decimal places, cases is a nonnegative count. Review case definitions and totals against the original affidavit. Newer dates supersede prior rows while the evidence remains. Same-date corrections require reconciliation. No records were imported into the pilot by these tests.

For the mobile logic test use Node 22.20 and run node --experimental-strip-types apps/mobile/tests/assemblies.mjs <snapshot.json> with a JSON array of all 75 GET /api/v1/elections?district=... responses. For the Python tests use a short unique --basetemp directory on Windows.

## Phase 5 mobile and pilot setup

Start with .\scripts\start-phone.ps1. The launcher prepares the optional push_devices table in the existing SQLite pilot. For a managed database, apply the Alembic revision b50c4e9a1201 through the normal migration workflow instead. Pillow is required for image processing.

1. Open Home > UP Assembly > district > seat > Local issues or use the same link inside a Chaupal. Trending counts support added over seven days, including newly submitted public reports with zero support. Recent also shows older published observations.
2. Sign in, file a report and select an optional before image. The form checks the most recent 500 visible reports in that area from the past 90 days for similar normalized titles. Similarity is a warning. Repeating the same normalized title by the same user in that area on the same observation date is blocked.
3. Home > Track my reports shows the most recent 100 reports with their full event histories in IST. Report authors can update published observations. These changes have no effect on government project records.
4. On a moderator account open Track my reports > Review queue. Inspect reports and images separately. Images must be JPEG, PNG or WebP, no more than 5 MB and 25 megapixels. Public access requires both an approved image and a published report. Citizen photos are observations, not official proof. Automated filters flag patterns for review and do not determine truth.
5. Use Alerts to manage notifications. Expo Go shows the in-app inbox. For native remote push, run npm run setup:push under apps/mobile on a networked host, configure the EAS project (EXPO_PUBLIC_EAS_PROJECT_ID) and Android GOOGLE_SERVICES_JSON or iOS push credentials. Build and install a development client with the Expo notifications plugin. Use a trusted HTTPS API and configure EXPO_ACCESS_TOKEN on the server if Expo push security is enabled. Enable report or reply push from Alerts on each device. Only generic notification text is sent. Transport is best effort, without automatic receipt polling or retries. Verify delivery with a second account, then disable push and repeat.

Automated tests use synthetic accounts, isolated SQLite and a mock Expo endpoint. Device delivery and the native module installation require a connected build environment.
