import re
from typing import Any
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
from jandata.geolocation.importer import GeoEntityInput, GeoRelationshipInput, slugify_geo


def parse_pmc_wards_html(
    html_text: str,
    district_key: str,
    source_url: str,
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """Parse Prayagraj Municipal Corporation Zone / Ward / Mohalla table (rowId=356)."""
    doc = BeautifulSoup(html_text, "html.parser")
    entities: list[GeoEntityInput] = []
    relationships: list[GeoRelationshipInput] = []

    ulb_ck = f"{district_key}:ulb:prayagraj-nagar-nigam"
    district_ck = f"district:{district_key}"

    entities.append(
        GeoEntityInput(
            canonical_key=ulb_ck,
            entity_type="ULB",
            name_en="Prayagraj Municipal Corporation",
            name_hi="प्रयागराज नगर निगम",
            external_authority="ULB_PORTAL",
            source_reference=source_url,
        )
    )
    relationships.append(
        GeoRelationshipInput(
            from_canonical_key=ulb_ck,
            to_canonical_key=district_ck,
            relationship_type="CONTAINED_IN",
            source_reference=source_url,
        )
    )

    for table in doc.find_all("table"):
        headers = [re.sub(r"\s+", " ", h.get_text()).strip().lower() for h in table.find_all("th")]
        if not (any("zone" in h for h in headers) and any("ward" in h for h in headers)):
            continue
        for row in table.find_all("tr"):
            cells = [re.sub(r"\s+", " ", c.get_text()).strip() for c in row.find_all("td", recursive=False)]
            if len(cells) < 4:
                continue
            zone_name, ward_raw, mohalla = cells[1], cells[2], cells[3]
            if not zone_name or not ward_raw:
                continue

            zone_ck = f"{district_key}:zone:{slugify_geo(zone_name)}"
            ward_ck = f"{district_key}:ward:{slugify_geo(ward_raw)}"

            m_ward = re.match(r"^(\d+)\s*[-–:]\s*(.+)$", ward_raw)
            ward_code = m_ward.group(1) if m_ward else None
            ward_name = m_ward.group(2).strip().title() if m_ward else ward_raw.title()

            entities.append(
                GeoEntityInput(
                    canonical_key=zone_ck,
                    entity_type="ZONE",
                    name_en=zone_name,
                    external_authority="ULB_PORTAL",
                    source_reference=source_url,
                )
            )
            entities.append(
                GeoEntityInput(
                    canonical_key=ward_ck,
                    entity_type="WARD",
                    name_en=ward_name,
                    external_authority="ULB_PORTAL",
                    external_code=ward_code,
                    source_reference=source_url,
                )
            )
            relationships.append(
                GeoRelationshipInput(
                    from_canonical_key=zone_ck,
                    to_canonical_key=ulb_ck,
                    relationship_type="ADMINISTRATIVE_PARENT",
                    source_reference=source_url,
                )
            )
            relationships.append(
                GeoRelationshipInput(
                    from_canonical_key=ward_ck,
                    to_canonical_key=zone_ck,
                    relationship_type="ADMINISTRATIVE_PARENT",
                    source_reference=source_url,
                )
            )
            relationships.append(
                GeoRelationshipInput(
                    from_canonical_key=ward_ck,
                    to_canonical_key=ulb_ck,
                    relationship_type="CONTAINED_IN",
                    source_reference=source_url,
                )
            )

            if mohalla:
                loc_ck = f"{district_key}:locality:{slugify_geo(ward_raw)}:{slugify_geo(mohalla)}"
                entities.append(
                    GeoEntityInput(
                        canonical_key=loc_ck,
                        entity_type="LOCALITY",
                        name_en=mohalla.title(),
                        external_authority="ULB_PORTAL",
                        source_reference=source_url,
                    )
                )
                relationships.append(
                    GeoRelationshipInput(
                        from_canonical_key=loc_ck,
                        to_canonical_key=ward_ck,
                        relationship_type="ADMINISTRATIVE_PARENT",
                        source_reference=source_url,
                    )
                )

    return entities, relationships


def parse_pmc_documents_html(html_text: str, page_url: str) -> list[dict[str, Any]]:
    doc = BeautifulSoup(html_text, "html.parser")
    results: list[dict[str, Any]] = []
    seen: set[str] = set()

    for anchor in doc.select("a[href]"):
        href = (anchor.get("href") or "").strip()
        if ".pdf" not in href.lower():
            continue
        full_url = urljoin(page_url, href)
        if full_url in seen:
            continue
        seen.add(full_url)
        label = re.sub(r"\s+", " ", anchor.get_text()).strip()
        if not label or label.lower() in {"view", "download", "click here"}:
            label = full_url.rsplit("/", 1)[-1]
        results.append(
            {
                "title": label,
                "pdf_url": full_url,
                "page_url": page_url,
            }
        )
    return results


class PrayagrajMCCollector(BaseCollector):
    """Collector for Prayagraj Municipal Corporation public PDFs and citizen notices."""

    adapter_name = "municipal_corporation_html"
    access_method = "HTML_LIST"

    def discover(self, context: CollectorContext) -> list[DiscoveredItem]:
        return [DiscoveredItem(url=context.base_url, item_type="HTML_LIST", page_number=1)]

    def fetch(self, item: DiscoveredItem, context: CollectorContext) -> FetchedPayload:
        return self.request_with_retry(item.url, context)

    def parse(
        self, payload: FetchedPayload, item: DiscoveredItem, context: CollectorContext
    ) -> list[dict[str, Any]]:
        html_text = payload.content.decode("utf-8", errors="replace")
        return parse_pmc_documents_html(html_text, payload.final_url)

    def normalize(
        self, extracted_record: dict[str, Any], context: CollectorContext
    ) -> NormalizedCandidate:
        title = extracted_record["title"]
        pdf_url = extracted_record["pdf_url"]
        fingerprint = build_dedup_fingerprint("prayagraj_mc", title, pdf_url)
        payload = {
            "record_type": "GOVERNMENT_NOTICE",
            "notice_type": "MUNICIPAL_DOCUMENT",
            "title": title,
            "department": "Prayagraj Municipal Corporation",
            "attachment_urls": [pdf_url],
            "source_url": extracted_record.get("page_url") or context.base_url,
        }
        return NormalizedCandidate(
            record_type="GOVERNMENT_NOTICE",
            external_reference=None,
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
