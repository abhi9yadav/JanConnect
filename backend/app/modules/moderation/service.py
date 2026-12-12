import hashlib
import re
from pathlib import Path
from typing import Optional

from fastapi import HTTPException

MODERATION_ROLES = {"COMMUNITY_MODERATOR", "DATA_REVIEWER", "DISTRICT_ADMIN", "SUPER_ADMIN"}

AADHAAR_LIKE_RE = re.compile(r"\b\d{4}[\s-]?\d{4}[\s-]?\d{4}\b")
ALLOWED_UPLOAD_EXTS = {".jpg", ".jpeg", ".png", ".webp", ".pdf"}
MAX_UPLOAD_BYTES = 5 * 1024 * 1024  # 5 MB


def check_and_scrub_text(text: str) -> tuple[str, bool, Optional[str]]:
    """
    Strip control characters and detect potential private identifiers (e.g., 12-digit ID numbers).
    Returns (cleaned_text, needs_moderation, flag_reason).
    """
    cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f]", "", text or "").strip()
    if AADHAAR_LIKE_RE.search(cleaned):
        scrubbed = AADHAAR_LIKE_RE.sub("[REDACTED-ID]", cleaned)
        return scrubbed, True, "PRIVATE_IDENTIFIER_DETECTED"
    if len(re.findall(r"(?:https?://|www\.)", cleaned, re.I)) >= 3 or re.search(
            r"(\S{3,})(?:\s+\1){4,}", cleaned, re.I):
        return cleaned, True, "POSSIBLE_SPAM"
    if re.search(r"forward (?:this )?to (?:all|\d+)|guaranteed (?:cash|benefit)|सबको भेजें|गारंटीड पैसा", cleaned, re.I):
        return cleaned, True, "CLAIM_REVIEW"
    return cleaned, False, None


def validate_and_store_citizen_upload(
    *,
    filename: str,
    content: bytes,
    content_type: str,
    local_root: str | Path = "data/citizen_media",
) -> tuple[str, str, int]:
    """Validate upload extension, size, and magic header; store locally with SHA-256."""
    if len(content) == 0:
        raise HTTPException(status_code=400, detail="Uploaded file is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="Uploaded file exceeds 5MB limit")

    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_UPLOAD_EXTS:
        raise HTTPException(status_code=400, detail=f"Disallowed file type: {ext}")

    # Basic magic byte verification
    if ext in {".jpg", ".jpeg"} and not content.startswith(b"\xff\xd8\xff"):
        raise HTTPException(status_code=400, detail="Invalid JPEG file signature")
    if ext == ".png" and not content.startswith(b"\x89PNG\r\n\x1a\n"):
        raise HTTPException(status_code=400, detail="Invalid PNG file signature")
    if ext == ".pdf" and not content.startswith(b"%PDF"):
        raise HTTPException(status_code=400, detail="Invalid PDF file signature")

    sha256 = hashlib.sha256(content).hexdigest()
    safe_name = re.sub(r"[^A-Za-z0-9._-]+", "_", Path(filename).name)[:120]
    target = Path(local_root) / sha256[:2] / f"{sha256}_{safe_name}"
    target.parent.mkdir(parents=True, exist_ok=True)
    if not target.exists():
        target.write_bytes(content)

    return f"file://{target.as_posix()}", sha256, len(content)
