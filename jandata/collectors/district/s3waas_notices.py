import re
from datetime import datetime
from typing import Any, Optional
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from jandata.collectors.base.collector import (
    BaseCollector,
    CollectorContext,
    DiscoveredItem,
    FetchedPayload,
    NormalizedCandidate,
    ValidationOutcome,
    build_dedup_fingerprint,
)


def parse_indian_date(raw: str) -> Optional[str]:
    """Parse DD/MM/YYYY or DD-MM-YYYY into ISO YYYY-MM-DD."""
    cleaned = re.sub(r"\s+", " ", raw or "").strip()
    if not cleaned:
        return None
    for fmt in ("%d/%m/%Y", "%d-%m-%Y", "%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(cleaned, fmt).date().isoformat()
        except ValueError:
            continue
    return None


def extract_reference_number(text: str) -> Optional[str]:
    patterns = [
        r"(?:NIT|Tender|Letter|Ref(?:erence)?)\s*(?:No\.?|Number)[:\-.\s]*([A-Za-z0-9/\-_]{2,60})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1).strip(" .,:;")
    return None


def parse_s3waas_notice_table(html_text: str, page_url: str) -> tuple[list[dict[str, Any]], Optional[str]]:
    """Parse S3WaaS notice table rows and discover the next pagination URL if present."""
    doc = BeautifulSoup(html_text, "html.parser")
    records: list[dict[str, Any]] = []

    for table in doc.find_all("table"):
        headers = [
            re.sub(r"\s+", " ", h.get_text()).strip().lower()
            for h in table.find_all("th")
        ]
        if not any("title" in h for h in headers):
            continue
        for row in table.find_all("tr"):
            cells = row.find_all("td", recursive=False)
            if len(cells) < 4:
                continue
            title = re.sub(r"\s+", " ", cells[0].get_text()).strip()
            description = re.sub(r"\s+", " ", cells[1].get_text()).strip() if len(cells) > 1 else ""
            start_date_raw = re.sub(r"\s+", " ", cells[2].get_text()).strip() if len(cells) > 2 else ""
            end_date_raw = re.sub(r"\s+", " ", cells[3].get_text()).strip() if len(cells) > 3 else ""

            attachments: list[dict[str, str]] = []
            if len(cells) > 4:
                for anchor in cells[4].select("a[href]"):
                    href = urljoin(page_url, anchor.get("href", "").strip())
                    label = re.sub(r"\s+", " ", anchor.get_text()).strip() or "Attachment"
                    if href:
                        attachments.append({"url": href, "label": label})

            if title:
                records.append(
                    {
                        "title": title,
                        "description": description or None,
                        "start_date_raw": start_date_raw or None,
                        "end_date_raw": end_date_raw or None,
                        "attachments": attachments,
                        "page_url": page_url,
                    }
                )

    next_url: Optional[str] = None
    next_links = [
        a["href"] for a in doc.select("a[href]")
        if "next" in " ".join(a.get("class", []))
        or "next" in a.get("aria-label", "").lower()
        or ("Next" in a.get_text() and "/page/" in a["href"])
    ]
    if next_links:
        candidate = urljoin(page_url, next_links[0].strip())
        if candidate != page_url:
            next_url = candidate

    return records, next_url


class S3WaaSNoticeCollector(BaseCollector):
    """Collector for NIC S3WaaS district notices, tenders, recruitment, and archives."""

    adapter_name = "district_s3waas_notices"
    access_method = "HTML_LIST"

    def discover(self, context: CollectorContext) -> list[DiscoveredItem]:
        items: list[DiscoveredItem] = []
        visited: set[str] = set()
        current_url: Optional[str] = context.base_url
        page_num = 1

        while current_url and current_url not in visited and page_num <= context.max_pages:
            visited.add(current_url)
            payload = self.request_with_retry(current_url, context)
            items.append(
                DiscoveredItem(
                    url=current_url,
                    item_type="HTML_LIST",
                    page_number=page_num,
                    metadata={"_prefetched_payload": payload},
                )
            )
            html_text = payload.content.decode("utf-8", errors="replace")
            _, next_url = parse_s3waas_notice_table(html_text, payload.final_url)
            current_url = next_url
            page_num += 1

        return items

    def fetch(self, item: DiscoveredItem, context: CollectorContext) -> FetchedPayload:
        prefetched = item.metadata.get("_prefetched_payload")
        if isinstance(prefetched, FetchedPayload):
            return prefetched
        return self.request_with_retry(item.url, context)

    def parse(
        self, payload: FetchedPayload, item: DiscoveredItem, context: CollectorContext
    ) -> list[dict[str, Any]]:
        html_text = payload.content.decode("utf-8", errors="replace")
        rows, _ = parse_s3waas_notice_table(html_text, payload.final_url)
        return rows

    def normalize(
        self, extracted_record: dict[str, Any], context: CollectorContext
    ) -> NormalizedCandidate:
        title = extracted_record["title"]
        desc = extracted_record.get("description")
        start_iso = parse_indian_date(extracted_record.get("start_date_raw") or "")
        end_iso = parse_indian_date(extracted_record.get("end_date_raw") or "")
        attachments = extracted_record.get("attachments") or []
        attachment_urls = [a["url"] for a in attachments]

        source_key_lower = context.source_key.lower()
        is_tender = "tender" in source_key_lower
        is_recruitment = "recruitment" in source_key_lower
        record_type = "TENDER" if is_tender else "GOVERNMENT_NOTICE"
        notice_type = (
            "TENDER"
            if is_tender
            else ("RECRUITMENT" if is_recruitment else "ANNOUNCEMENT")
        )
        is_archive = "past" in source_key_lower
        ref = extract_reference_number(f"{title} {desc or ''}")

        first_att = attachment_urls[0] if attachment_urls else ""
        fingerprint = build_dedup_fingerprint(
            record_type, title, start_iso or "", first_att or extracted_record.get("page_url", "")
        )

        payload = {
            "record_type": record_type,
            "notice_type": notice_type,
            "external_reference": ref,
            "title": title,
            "description": desc,
            "published_date": start_iso,
            "expiry_date": end_iso,
            "is_archived": is_archive,
            "attachment_urls": attachment_urls,
            "attachments": attachments,
            "source_url": extracted_record.get("page_url") or context.base_url,
            "raw_dates": {
                "start_date_raw": extracted_record.get("start_date_raw"),
                "end_date_raw": extracted_record.get("end_date_raw"),
            },
        }
        evidence = [
            {
                "field_name": "title",
                "page_number": None,
                "excerpt_text": title[:500],
                "source_url": payload["source_url"],
            }
        ]
        return NormalizedCandidate(
            record_type=record_type,
            external_reference=ref,
            title=title,
            dedup_fingerprint=fingerprint,
            payload=payload,
            evidence=evidence,
            confidence=0.95 if start_iso or not extracted_record.get("start_date_raw") else 0.75,
        )

    def validate(
        self, normalized_record: NormalizedCandidate, context: CollectorContext
    ) -> ValidationOutcome:
        base_out = super().validate(normalized_record, context)
        raw_start = normalized_record.payload.get("raw_dates", {}).get("start_date_raw")
        if raw_start and not normalized_record.payload.get("published_date"):
            base_out.needs_review = True
            base_out.review_reason = "UNPARSEABLE_PUBLISHED_DATE"
        return base_out
