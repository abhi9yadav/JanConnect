#!/usr/bin/env bash
set -euo pipefail

# Automated PostgreSQL backup wrapper for Docker / EC2 cron
OUT_DIR="${1:-./backups}"
DB_URL="${DATABASE_URL:?DATABASE_URL must be set}"

python scripts/backup_db.py backup --database-url "$DB_URL" --out-dir "$OUT_DIR"
