"""Database backup and restore utility for JanConnect (PostgreSQL & SQLite)."""

import hashlib
import shutil
import sqlite3
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

import click


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        while chunk := fh.read(65536):
            h.update(chunk)
    return h.hexdigest()


@click.group()
def cli() -> None:
    """Backup and restore commands for JanConnect databases."""


@cli.command("backup")
@click.option("--database-url", required=True)
@click.option("--out-dir", default="backups", show_default=True)
def backup_db(database_url: str, out_dir: str) -> None:
    """Create a timestamped backup and SHA-256 manifest."""
    dest_dir = Path(out_dir)
    dest_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    if database_url.startswith("sqlite:///"):
        src_path = Path(database_url.replace("sqlite:///", "", 1))
        if not src_path.exists():
            raise click.ClickException(f"SQLite DB not found: {src_path}")
        backup_file = dest_dir / f"janconnect_{ts}.sqlite"
        with sqlite3.connect(src_path) as src_conn, sqlite3.connect(backup_file) as dst_conn:
            src_conn.backup(dst_conn)
    elif database_url.startswith("postgresql"):
        parsed = urlparse(database_url.replace("+psycopg", ""))
        backup_file = dest_dir / f"janconnect_{ts}.dump"
        cmd = [
            "pg_dump",
            "-Fc",
            "-h",
            parsed.hostname or "localhost",
            "-p",
            str(parsed.port or 5432),
            "-U",
            parsed.username or "janconnect",
            "-f",
            str(backup_file),
            parsed.path.lstrip("/"),
        ]
        subprocess.run(cmd, check=True)
    else:
        raise click.ClickException("Unsupported database URL scheme")

    digest = _sha256(backup_file)
    manifest = backup_file.with_suffix(backup_file.suffix + ".sha256")
    manifest.write_text(f"{digest}  {backup_file.name}\n", encoding="utf-8")
    click.echo(f"Backup created: {backup_file} (sha256={digest})")


@cli.command("restore")
@click.option("--backup-file", required=True, type=click.Path(exists=True))
@click.option("--target-url", required=True)
def restore_db(backup_file: str, target_url: str) -> None:
    """Verify checksum (if present) and restore a backup into target_url."""
    src_file = Path(backup_file)
    manifest = src_file.with_suffix(src_file.suffix + ".sha256")
    if manifest.exists():
        expected = manifest.read_text(encoding="utf-8").split()[0]
        actual = _sha256(src_file)
        if expected != actual:
            raise click.ClickException("Backup SHA-256 verification failed!")

    if target_url.startswith("sqlite:///"):
        dst_path = Path(target_url.replace("sqlite:///", "", 1))
        dst_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(src_file, dst_path)
    elif target_url.startswith("postgresql"):
        parsed = urlparse(target_url.replace("+psycopg", ""))
        cmd = [
            "pg_restore",
            "--clean",
            "--if-exists",
            "-h",
            parsed.hostname or "localhost",
            "-p",
            str(parsed.port or 5432),
            "-U",
            parsed.username or "janconnect",
            "-d",
            parsed.path.lstrip("/"),
            str(src_file),
        ]
        subprocess.run(cmd, check=True)
    else:
        raise click.ClickException("Unsupported target database URL scheme")

    click.echo(f"Restored {src_file} into {target_url}")


if __name__ == "__main__":
    cli()
