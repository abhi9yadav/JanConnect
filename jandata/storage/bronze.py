import hashlib
import re
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional
from urllib.parse import urlparse
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.core.config import get_settings
from backend.app.models.ingestion import RawDocument


def compute_sha256(content: bytes) -> str:
    return hashlib.sha256(content).hexdigest()


def safe_filename_from_url(url: str, default_ext: str = ".bin") -> str:
    parsed = urlparse(url)
    name = Path(parsed.path).name or "document"
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", name).strip("._")
    if not cleaned:
        cleaned = f"document{default_ext}"
    return cleaned[:180]


@dataclass
class BronzeStoreResult:
    raw_document: RawDocument
    is_duplicate: bool
    storage_uri: str


class BronzeStorageBackend:
    """Stores immutable Bronze raw bytes locally or in S3/MinIO, keyed by source & SHA-256."""

    def __init__(self, local_root: str | Path = "data/raw_bronze"):
        self.local_root = Path(local_root)
        self.settings = get_settings()

    def _object_key(self, source_key: str, sha256: str, filename: str) -> str:
        return f"{source_key}/{sha256[:2]}/{sha256}_{filename}"

    def _write_local(self, object_key: str, content: bytes) -> str:
        target = self.local_root / object_key
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(content)
        return f"file://{target.as_posix()}"

    def _try_write_s3(self, object_key: str, content: bytes, content_type: str) -> Optional[str]:
        if not self.settings.s3_endpoint_url or self.settings.app_env == "test":
            return None
        try:
            import boto3
            from botocore.config import Config

            client = boto3.client(
                "s3",
                endpoint_url=self.settings.s3_endpoint_url,
                aws_access_key_id=self.settings.s3_access_key,
                aws_secret_access_key=self.settings.s3_secret_key,
                region_name=self.settings.s3_region,
                config=Config(connect_timeout=2, read_timeout=3, retries={"max_attempts": 1}),
            )
            client.put_object(
                Bucket=self.settings.s3_bucket_raw,
                Key=object_key,
                Body=content,
                ContentType=content_type,
            )
            return f"s3://{self.settings.s3_bucket_raw}/{object_key}"
        except Exception:
            return None

    def put_raw_document(
        self,
        db: Session,
        *,
        source_id: UUID,
        source_key: str,
        run_id: Optional[UUID],
        source_url: str,
        content: bytes,
        content_type: str,
        http_status: Optional[int],
        etag: Optional[str] = None,
        last_modified_header: Optional[str] = None,
        original_filename: Optional[str] = None,
        dry_run: bool = False,
    ) -> BronzeStoreResult:
        sha256 = compute_sha256(content)
        existing = db.scalar(
            select(RawDocument).where(
                RawDocument.source_id == source_id,
                RawDocument.sha256_checksum == sha256,
            )
        )
        if existing is not None:
            return BronzeStoreResult(
                raw_document=existing,
                is_duplicate=True,
                storage_uri=existing.storage_uri,
            )

        filename = original_filename or safe_filename_from_url(source_url)
        object_key = self._object_key(source_key, sha256, filename)

        if dry_run:
            storage_uri = f"dry-run://{object_key}"
            doc = RawDocument(
                source_id=source_id,
                run_id=run_id,
                source_url=source_url,
                fetched_at=datetime.now(timezone.utc),
                content_type=content_type,
                sha256_checksum=sha256,
                http_status=http_status,
                original_filename=filename,
                storage_uri=storage_uri,
                etag=etag,
                last_modified_header=last_modified_header,
                byte_size=len(content),
            )
            return BronzeStoreResult(raw_document=doc, is_duplicate=False, storage_uri=storage_uri)

        storage_uri = self._try_write_s3(object_key, content, content_type)
        if storage_uri is None:
            storage_uri = self._write_local(object_key, content)

        doc = RawDocument(
            source_id=source_id,
            run_id=run_id,
            source_url=source_url,
            fetched_at=datetime.now(timezone.utc),
            content_type=content_type,
            sha256_checksum=sha256,
            http_status=http_status,
            original_filename=filename,
            storage_uri=storage_uri,
            etag=etag,
            last_modified_header=last_modified_header,
            byte_size=len(content),
        )
        db.add(doc)
        db.flush()
        return BronzeStoreResult(raw_document=doc, is_duplicate=False, storage_uri=storage_uri)
