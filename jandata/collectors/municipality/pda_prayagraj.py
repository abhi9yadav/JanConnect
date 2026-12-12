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
    build_dedup_fingerprint,
)
from jandata.collectors.district.s3waas_notices import extract_reference_number


def parse_pda_date(text: str) -> Optional[str]:
    """Parse dates like '28 November 2026', '30 Nov 2026', or '30-11-2026'."""
    patterns = [
        (r"(\d{1,2}\s+[A-Za-z]+\s+\d{4})", ["%d %B %Y", "%d %b %Y"]),
        (r"(\d{1,2}[-/]\d{1,2}[-/]\d{4})", ["%d-%m-%Y", "%d/%m/%Y"]),
    ]
    for pat, fmts in patterns:
        m = re.search(pat, text or "")
        if not m:
            continue
        raw = m.group(1)
        for fmt in fmts:
            try:
                return datetime.strptime(raw, fmt).date().isoformat()
            except ValueError:
                continue
    return None


def parse_pda_homepage_links(html_text: str, page_url: str) -> list[dict[str, Any]]:
    doc = BeautifulSoup(html_text, "html.parser")
    items: list[dict[str, Any]] = []
    seen_urls: set[str] = set()

    for anchor in doc.select("a[href]"):
        href_raw = (anchor.get("href") or "").strip()
        if ".pdf" not in href_raw.lower():
            continue
        full_url = urljoin(page_url, href_raw)
        if full_url in seen_urls:
            continue
        seen_urls.add(full_url)

        title = re.sub(r"\s+", " ", anchor.get_text()).lstrip("•* ").strip()
        if not title:
            continue

        lower_href = href_raw.lower()
        is_tender = "/tender/" in lower_href or "tender" in title.lower() or "nit" in title.lower()
        items.append(
            {
                "title": title,
                "pdf_url": full_url,
                "is_tender": is_tender,
                "page_url": page_url,
            }
        )
    return items


class PDAPrayagrajCollector(BaseCollector):
    """Collector for Prayagraj Development Authority (pdaprayagraj.org) tenders and notices."""

    adapter_name = "development_authority_html"
    access_method = "HTML_LIST"

    def discover(self, context: CollectorContext) -> list[DiscoveredItem]:
        return [DiscoveredItem(url=context.base_url, item_type="HTML_LIST", page_number=1)]

    def fetch(self, item: DiscoveredItem, context: CollectorContext) -> FetchedPayload:
        return self.request_with_retry(item.url, context)

    def parse(
        self, payload: FetchedPayload, item: DiscoveredItem, context: CollectorContext
    ) -> list[dict[str, Any]]:
        html_text = payload.content.decode("utf-8", errors="replace")
        return parse_pda_homepage_links(html_text, payload.final_url)

    def normalize(
        self, extracted_record: dict[str, Any], context: CollectorContext
    ) -> NormalizedCandidate:
        title = extracted_record["title"]
        pdf_url = extracted_record["pdf_url"]
        is_tender = bool(extracted_record.get("is_tender"))
        record_type = "TENDER" if is_tender else "GOVERNMENT_NOTICE"
        pub_date = parse_pda_date(f"{title} {pdf_url}")
        ref = extract_reference_number(title)
        fingerprint = build_dedup_fingerprint("pda_prayagraj", record_type, title, pdf_url)

        payload = {
            "record_type": record_type,
            "notice_type": "TENDER" if is_tender else "ANNOUNCEMENT",
            "external_reference": ref,
            "title": title,
            "department": "Prayagraj Development Authority",
            "published_date": pub_date,
            "attachment_urls": [pdf_url],
            "requires_ocr": "scan" in pdf_url.lower(),
            "source_url": extracted_record.get("page_url") or context.base_url,
        }
        return NormalizedCandidate(
            record_type=record_type,
            external_reference=ref,
            title=title,
            dedup_fingerprint=fingerprint,
            payload=payload,
            evidence=[
                {
                    "field_name": "title",
                    "page_number": None,
                    "excerpt_text": title[:500],
                    "source_url": pdf_url,
                }
            ],
            confidence=0.85,
        )
