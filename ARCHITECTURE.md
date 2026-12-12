# JanConnect Architecture (`ARCHITECTURE.md`)

## 1. System Overview

JanConnect follows a **modular monolith** architecture with two logically separated products sharing core storage infrastructure:

```text
+-----------------------------------------------------------------------+
|                       PRODUCT A: JANDATA ENGINE                       |
|  collectors -> raw Bronze (MinIO + DB) -> parsers/extractors ->       |
|  normalizers -> geolocation -> deduplication -> review queue -> Gold  |
+-----------------------------------+-----------------------------------+
                                    |
                     PostgreSQL + PostGIS + Redis + MinIO
                                    |
+-----------------------------------+-----------------------------------+
|                       PRODUCT B: JANCONNECT APP                       |
|  FastAPI REST API (/api/v1/*) -> Admin Dashboard (apps/admin)         |
|                               -> Citizen Web PWA (apps/web)           |
+-----------------------------------------------------------------------+
```

## 2. Geography Architecture (Non-Hierarchical Multi-System)

Administrative (rural & urban) and electoral geographies are modeled as a directed, typed graph (`geographic_entities` + `geographic_relationships`) with separate `external_identifiers` (LGD codes, Census 2011 codes, ECI constituency codes), `geographic_aliases` (English, Hindi, historical aliases like *Allahabad* <-> *Prayagraj*), and optional `geographic_boundaries` (PostGIS MultiPolygon).

## 3. Data Layers

- **Bronze (`raw_documents`, MinIO `janconnect-raw-bronze`)**: Immutable original HTML, PDF, CSV, Excel, JSON payloads indexed by SHA-256, source URL, HTTP status, ETag, Last-Modified, and fetch timestamp.
- **Silver (`extracted_records`, `extraction_evidence`, `normalization_errors`, `review_tasks`, `data_conflicts`)**: Parsed, standardized, and deduplicated candidate records awaiting or passing verification.
- **Gold (`development_projects`, `project_events`, `project_financial_records`, `government_notices`, `tenders`, `government_schemes`)**: Source-attributed, reviewed records served on public APIs.

## 4. Configuration-Driven District Expansion

District behavior is driven by YAML files in `configs/districts/<district>.yaml` (e.g., `prayagraj.yaml`) validated and onboarded via `python -m jandata.cli district validate|onboard`.
