# JanConnect Deployment & Operations Runbook (`docs/DEPLOYMENT.md`)

## 1. Local / Single-Node Docker Compose Deployment

### Startup
```bash
cp .env.example .env
# Edit .env with strong SECRET_KEY and DB credentials
docker compose up --build -d
```

### Post-Start Initialization
```bash
# 1. Run Alembic migrations (automatically invoked by Dockerfile.backend on startup, or manually)
docker compose exec backend alembic -c backend/alembic.ini upgrade head

# 2. Onboard Prayagraj geography & source registry
docker compose exec backend python -m jandata.cli district onboard --config configs/districts/prayagraj.yaml --live-portal --include-villages

# 3. Create initial administrator
docker compose exec backend python -m jandata.cli admin create-user --email admin@janconnect.in --password '<STRONG_PASSWORD>' --role SUPER_ADMIN

# 4. Run initial collection & processing
docker compose exec backend python -m jandata.cli ingest run --district prayagraj --max-pages 4
docker compose exec backend python -m jandata.cli ingest process --district prayagraj
```

### Exposed Services
- Citizen Web App (`apps/web`): `http://localhost:3000`
- Internal Admin Console (`apps/admin`): `http://localhost:3001`
- FastAPI Backend & OpenAPI: `http://localhost:8000` (`/api/v1/openapi.json`, `/health`, `/health/ready`)
- MinIO Console: `http://localhost:9001`

---

## 2. Low-Cost Production Architecture (AWS Pilot)

Designed to avoid premature Kubernetes/Kafka costs during district pilots:
- **Compute**: Single ECS Fargate cluster or EC2 instance running `backend`, `jandata-worker`, `jandata-scheduler`, `web`, and `admin` containers behind an ALB with TLS (ACM).
- **Database**: Amazon RDS PostgreSQL 16 with `postgis`, `pg_trgm`, and `unaccent` extensions enabled + automated daily RDS snapshots.
- **Object Storage & CDN**: Amazon S3 (`janconnect-raw-bronze`, `janconnect-citizen-media`) + CloudFront for static frontend assets.
- **Secrets & Monitoring**: AWS Secrets Manager for `DATABASE_URL`, `SECRET_KEY`, and optional `OGD_DATA_GOV_API_KEY`; CloudWatch structured JSON log ingestion + `/health/ready` ALB target checks.

---

## 3. Database Backup & Restore

```bash
# Backup (PostgreSQL or SQLite)
python scripts/backup_db.py backup --database-url "$DATABASE_URL" --out-dir ./backups

# Restore (verifies SHA-256 manifest automatically)
python scripts/backup_db.py restore --backup-file ./backups/janconnect_<timestamp>.dump --target-url "$DATABASE_URL"
```

---

## 4. Pre-Launch Legal & Data Quality Checklist

1. Legal review of DPDPA 2023 consent notices, IT Rules 2021 intermediary grievance officer details, and GODL-India / govt portal attribution.
2. Confirm `FEATURE_ADS_ENABLED=false` during pilot validation.
3. Publish district data coverage limitations alongside area dashboards (see `DATA_QUALITY.md`).
