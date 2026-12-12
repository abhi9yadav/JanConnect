import hashlib
import logging
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Optional

import httpx

from backend.app.core.config import get_settings
from jandata.security.url_guard import validate_outbound_url

logger = logging.getLogger("jandata.collectors")


@dataclass
class CollectorContext:
    source_key: str
    base_url: str
    allowed_domains: list[str]
    rate_limit_rps: float = 0.5
    timeout_seconds: int = 20
    max_retries: int = 3
    max_pages: int = 3
    fetch_attachments: bool = False
    dry_run: bool = False
    checkpoint_value: Optional[str] = None
    http_client: Optional[httpx.Client] = None
    extra: dict[str, Any] = field(default_factory=dict)


@dataclass
class DiscoveredItem:
    url: str
    item_type: str  # HTML_LIST, HTML_DETAIL, PDF_DOCUMENT, API_PAGE, etc.
    page_number: int = 1
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass
class FetchedPayload:
    url: str
    final_url: str
    status_code: int
    content_type: str
    content: bytes
    etag: Optional[str] = None
    last_modified: Optional[str] = None
    fetched_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    not_modified: bool = False


@dataclass
class NormalizedCandidate:
    record_type: str
    external_reference: Optional[str]
    title: str
    dedup_fingerprint: str
    payload: dict[str, Any]
    evidence: list[dict[str, Any]] = field(default_factory=list)
    confidence: float = 0.9


@dataclass
class ValidationOutcome:
    is_valid: bool
    errors: list[str] = field(default_factory=list)
    needs_review: bool = False
    review_reason: Optional[str] = None


def build_dedup_fingerprint(*parts: Optional[str]) -> str:
    joined = "|".join((p or "").strip().lower() for p in parts)
    return hashlib.sha256(joined.encode("utf-8")).hexdigest()[:32]


class BaseCollector(ABC):
    """Abstract base adapter enforced across all JanData Engine collectors."""

    adapter_name: str = "base"
    access_method: str = "HTML_LIST"

    def __init__(self) -> None:
        self._last_request_ts: float = 0.0
        self.settings = get_settings()

    def _respect_rate_limit(self, rate_limit_rps: float) -> None:
        if rate_limit_rps <= 0:
            return
        min_interval = 1.0 / rate_limit_rps
        elapsed = time.monotonic() - self._last_request_ts
        if self._last_request_ts > 0 and elapsed < min_interval:
            time.sleep(min_interval - elapsed)
        self._last_request_ts = time.monotonic()

    def request_with_retry(
        self,
        url: str,
        context: CollectorContext,
        *,
        conditional_etag: Optional[str] = None,
        conditional_last_modified: Optional[str] = None,
    ) -> FetchedPayload:
        validate_outbound_url(url, context.allowed_domains, resolve_dns=True)

        headers = {"User-Agent": self.settings.jandata_user_agent}
        if conditional_etag:
            headers["If-None-Match"] = conditional_etag
        if conditional_last_modified:
            headers["If-Modified-Since"] = conditional_last_modified

        own_client = context.http_client is None
        client = context.http_client or httpx.Client(
            timeout=context.timeout_seconds, follow_redirects=True
        )
        try:
            attempt = 0
            while True:
                self._respect_rate_limit(context.rate_limit_rps)
                try:
                    resp = client.get(url, headers=headers)
                    # Re-validate final redirect destination against SSRF policy
                    validate_outbound_url(str(resp.url), context.allowed_domains, resolve_dns=False)
                    if resp.status_code == 304:
                        return FetchedPayload(
                            url=url,
                            final_url=str(resp.url),
                            status_code=304,
                            content_type=resp.headers.get("content-type", "application/octet-stream"),
                            content=b"",
                            etag=resp.headers.get("etag"),
                            last_modified=resp.headers.get("last-modified"),
                            not_modified=True,
                        )
                    if resp.status_code in {429, 500, 502, 503, 504} and attempt < context.max_retries:
                        raise httpx.HTTPStatusError(
                            f"Transient HTTP {resp.status_code}",
                            request=resp.request,
                            response=resp,
                        )
                    resp.raise_for_status()
                    return FetchedPayload(
                        url=url,
                        final_url=str(resp.url),
                        status_code=resp.status_code,
                        content_type=resp.headers.get("content-type", "application/octet-stream"),
                        content=resp.content,
                        etag=resp.headers.get("etag"),
                        last_modified=resp.headers.get("last-modified"),
                    )
                except (httpx.TimeoutException, httpx.TransportError, httpx.HTTPStatusError) as exc:
                    if isinstance(exc, httpx.HTTPStatusError) and exc.response.status_code not in {
                        429,
                        500,
                        502,
                        503,
                        504,
                    }:
                        raise
                    if attempt >= context.max_retries:
                        raise
                    backoff = min(2.0**attempt, 16.0)
                    logger.warning(
                        "Retrying %s (attempt %d/%d) after %s: %s",
                        url,
                        attempt + 1,
                        context.max_retries,
                        type(exc).__name__,
                        exc,
                    )
                    time.sleep(backoff)
                    attempt += 1
        finally:
            if own_client:
                client.close()

    @abstractmethod
    def discover(self, context: CollectorContext) -> list[DiscoveredItem]:
        """Discover candidate URLs or items to fetch."""

    @abstractmethod
    def fetch(self, item: DiscoveredItem, context: CollectorContext) -> FetchedPayload:
        """Fetch raw payload for a discovered item."""

    @abstractmethod
    def parse(self, payload: FetchedPayload, item: DiscoveredItem, context: CollectorContext) -> list[dict[str, Any]]:
        """Parse raw bytes/HTML/JSON/CSV into raw extracted dicts."""

    @abstractmethod
    def normalize(self, extracted_record: dict[str, Any], context: CollectorContext) -> NormalizedCandidate:
        """Convert extracted record into standardized Silver schema."""

    def validate(self, normalized_record: NormalizedCandidate, context: CollectorContext) -> ValidationOutcome:
        """Validate normalized Silver record before staging/review."""
        errors: list[str] = []
        if not normalized_record.title or not normalized_record.title.strip():
            errors.append("Missing required title")
        if not normalized_record.payload.get("source_url"):
            errors.append("Missing required source_url")
        return ValidationOutcome(is_valid=len(errors) == 0, errors=errors)
