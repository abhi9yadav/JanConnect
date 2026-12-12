import re
from typing import Optional

import httpx

from backend.app.core.config import get_settings
from jandata.config_loader import DistrictConfig
from jandata.geolocation.importer import (
    GeoAliasInput,
    GeoEntityInput,
    GeoIdentifierInput,
    GeoRelationshipInput,
    slugify_geo,
)
from jandata.security.url_guard import validate_outbound_url

_PLACEHOLDER_VALUES = {"", "-", "–", "—", "na", "n/a", "nil", "none", "null"}


def _parse_html(text: str):
    from bs4 import BeautifulSoup

    return BeautifulSoup(text, "html.parser")


def is_valid_place_name(name: str) -> bool:
    cleaned = re.sub(r"\s+", " ", name).strip()
    if cleaned.lower() in _PLACEHOLDER_VALUES:
        return False
    return bool(re.search(r"[A-Za-z0-9\u0900-\u097F]", cleaned))


def parse_code_and_name(raw_text: str) -> tuple[Optional[str], str]:
    """Parse strings like '51 – Phulpur' or '254 - Phaphamau' into ('51', 'Phulpur')."""
    cleaned = re.sub(r"\s+", " ", raw_text).strip()
    m = re.match(r"^(\d+)\s*[–\-:]\s*(.+)$", cleaned)
    if m:
        return m.group(1).strip(), m.group(2).strip()
    return None, cleaned


def parse_admin_setup_html(
    html_text: str,
    district_key: str,
    source_url: str,
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """Parse Tehsils & Blocks table from NIC S3WaaS /administrative-setup/ page."""
    doc = _parse_html(html_text)
    entities: list[GeoEntityInput] = []
    relationships: list[GeoRelationshipInput] = []
    district_ck = f"district:{district_key}"

    for row in doc.select("table tr"):
        cells = [re.sub(r"\s+", " ", c.get_text()).strip() for c in row.find_all("td", recursive=False)]
        if len(cells) < 3:
            continue
        tehsil_name = cells[1]
        blocks_raw = cells[2]
        if not is_valid_place_name(tehsil_name):
            continue

        tehsil_ck = f"{district_key}:tehsil:{slugify_geo(tehsil_name)}"
        entities.append(
            GeoEntityInput(
                canonical_key=tehsil_ck,
                entity_type="TEHSIL",
                name_en=tehsil_name,
                external_authority="DISTRICT_PORTAL",
                source_reference=source_url,
            )
        )
        relationships.append(
            GeoRelationshipInput(
                from_canonical_key=tehsil_ck,
                to_canonical_key=district_ck,
                relationship_type="ADMINISTRATIVE_PARENT",
                source_reference=source_url,
            )
        )

        if not is_valid_place_name(blocks_raw):
            continue

        for block_name in [b.strip() for b in blocks_raw.split(",") if is_valid_place_name(b)]:
            block_ck = f"{district_key}:block:{slugify_geo(block_name)}"
            entities.append(
                GeoEntityInput(
                    canonical_key=block_ck,
                    entity_type="BLOCK",
                    name_en=block_name,
                    external_authority="DISTRICT_PORTAL",
                    source_reference=source_url,
                )
            )
            relationships.append(
                GeoRelationshipInput(
                    from_canonical_key=block_ck,
                    to_canonical_key=tehsil_ck,
                    relationship_type="ADMINISTRATIVE_PARENT",
                    source_reference=source_url,
                )
            )
            relationships.append(
                GeoRelationshipInput(
                    from_canonical_key=block_ck,
                    to_canonical_key=district_ck,
                    relationship_type="CONTAINED_IN",
                    source_reference=source_url,
                )
            )

    return entities, relationships


def parse_development_blocks_html(
    html_text: str,
    district_key: str,
    source_url: str,
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """Parse /development-block/ table: S.No. | Block | Tehsil."""
    doc = _parse_html(html_text)
    entities: list[GeoEntityInput] = []
    relationships: list[GeoRelationshipInput] = []
    district_ck = f"district:{district_key}"

    for row in doc.select("table tr"):
        cells = [re.sub(r"\s+", " ", c.get_text()).strip() for c in row.find_all("td", recursive=False)]
        if len(cells) < 3:
            continue
        block_name, tehsil_name = cells[1], cells[2]
        if not is_valid_place_name(block_name):
            continue
        block_ck = f"{district_key}:block:{slugify_geo(block_name)}"
        entities.append(
            GeoEntityInput(
                canonical_key=block_ck,
                entity_type="BLOCK",
                name_en=block_name,
                external_authority="DISTRICT_PORTAL",
                source_reference=source_url,
            )
        )
        relationships.append(
            GeoRelationshipInput(
                from_canonical_key=block_ck,
                to_canonical_key=district_ck,
                relationship_type="CONTAINED_IN",
                source_reference=source_url,
            )
        )
        if is_valid_place_name(tehsil_name):
            tehsil_ck = f"{district_key}:tehsil:{slugify_geo(tehsil_name)}"
            relationships.append(
                GeoRelationshipInput(
                    from_canonical_key=block_ck,
                    to_canonical_key=tehsil_ck,
                    relationship_type="ADMINISTRATIVE_PARENT",
                    source_reference=source_url,
                )
            )

    return entities, relationships


def parse_constituencies_html(
    html_text: str,
    district_key: str,
    source_url: str,
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """Parse Parliamentary and Assembly Constituencies + ELECTORAL_OVERLAP edges."""
    doc = _parse_html(html_text)
    entities: list[GeoEntityInput] = []
    relationships: list[GeoRelationshipInput] = []
    district_ck = f"district:{district_key}"

    for table in doc.find_all("table"):
        headers = [re.sub(r"\s+", " ", h.get_text()).strip().lower() for h in table.find_all("th")]
        if any("assembly constituency" in h for h in headers):
            for row in table.find_all("tr"):
                cells = [re.sub(r"\s+", " ", c.get_text()).strip() for c in row.find_all("td", recursive=False)]
                if len(cells) < 3:
                    continue
                pc_code, pc_name = parse_code_and_name(cells[1])
                ac_code, ac_name = parse_code_and_name(cells[2])
                if not is_valid_place_name(ac_name) or not is_valid_place_name(pc_name):
                    continue

                pc_ck = f"eci:pc:{pc_code or slugify_geo(pc_name)}"
                ac_ck = f"eci:ac:{ac_code or slugify_geo(ac_name)}"

                entities.append(
                    GeoEntityInput(
                        canonical_key=pc_ck,
                        entity_type="PARLIAMENTARY_CONSTITUENCY",
                        name_en=pc_name,
                        external_authority="ECI",
                        external_code=pc_code,
                        source_reference=source_url,
                        identifiers=(
                            [GeoIdentifierInput(authority="ECI", identifier_value=pc_code, is_primary=True, source_reference=source_url)]
                            if pc_code
                            else []
                        ),
                    )
                )
                entities.append(
                    GeoEntityInput(
                        canonical_key=ac_ck,
                        entity_type="ASSEMBLY_CONSTITUENCY",
                        name_en=ac_name,
                        external_authority="ECI",
                        external_code=ac_code,
                        source_reference=source_url,
                        identifiers=(
                            [GeoIdentifierInput(authority="ECI", identifier_value=ac_code, is_primary=True, source_reference=source_url)]
                            if ac_code
                            else []
                        ),
                    )
                )
                relationships.append(
                    GeoRelationshipInput(
                        from_canonical_key=ac_ck,
                        to_canonical_key=pc_ck,
                        relationship_type="CONTAINED_IN",
                        source_reference=source_url,
                    )
                )
                relationships.append(
                    GeoRelationshipInput(
                        from_canonical_key=ac_ck,
                        to_canonical_key=district_ck,
                        relationship_type="ELECTORAL_OVERLAP",
                        source_reference=source_url,
                    )
                )
                relationships.append(
                    GeoRelationshipInput(
                        from_canonical_key=pc_ck,
                        to_canonical_key=district_ck,
                        relationship_type="ELECTORAL_OVERLAP",
                        source_reference=source_url,
                    )
                )

    return entities, relationships


def parse_tehsil_villages_html(
    html_text: str,
    district_key: str,
    tehsil_name: str,
    source_url: str,
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """Parse Tehsil village table: S.No. | Census Code | Name of the Village."""
    doc = _parse_html(html_text)
    entities: list[GeoEntityInput] = []
    relationships: list[GeoRelationshipInput] = []
    tehsil_ck = f"{district_key}:tehsil:{slugify_geo(tehsil_name)}"
    district_ck = f"district:{district_key}"

    for row in doc.select("table tr"):
        cells = [re.sub(r"\s+", " ", c.get_text()).strip() for c in row.find_all("td", recursive=False)]
        if len(cells) < 3:
            continue
        census_code = cells[1]
        village_name = cells[2]
        if not is_valid_place_name(village_name):
            continue
        village_ck = (
            f"{district_key}:village:c2011:{census_code}"
            if census_code and census_code.isdigit()
            else f"{district_key}:village:{slugify_geo(tehsil_name)}:{slugify_geo(village_name)}"
        )
        entities.append(
            GeoEntityInput(
                canonical_key=village_ck,
                entity_type="VILLAGE",
                name_en=village_name,
                external_authority="CENSUS_2011" if census_code.isdigit() else "DISTRICT_PORTAL",
                external_code=census_code if census_code.isdigit() else None,
                source_reference=source_url,
                identifiers=(
                    [
                        GeoIdentifierInput(
                            authority="CENSUS_2011",
                            identifier_value=census_code,
                            is_primary=True,
                            source_reference=source_url,
                        )
                    ]
                    if census_code.isdigit()
                    else []
                ),
            )
        )
        relationships.append(
            GeoRelationshipInput(
                from_canonical_key=village_ck,
                to_canonical_key=tehsil_ck,
                relationship_type="ADMINISTRATIVE_PARENT",
                source_reference=source_url,
            )
        )
        relationships.append(
            GeoRelationshipInput(
                from_canonical_key=village_ck,
                to_canonical_key=district_ck,
                relationship_type="CONTAINED_IN",
                source_reference=source_url,
            )
        )

    return entities, relationships


def build_base_hierarchy_from_config(
    district_cfg: DistrictConfig,
    source_url: str,
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """Create Country, State, and District entities with aliases from YAML config."""
    country_ck = f"country:{slugify_geo(district_cfg.district.country)}"
    state_ck = f"state:{slugify_geo(district_cfg.district.state)}"
    district_ck = f"district:{district_cfg.district.key}"

    country = GeoEntityInput(
        canonical_key=country_ck,
        entity_type="COUNTRY",
        name_en=district_cfg.district.country,
        name_hi="भारत" if district_cfg.district.country.lower() == "india" else None,
        external_authority="CONFIG",
        source_reference=source_url,
    )
    state = GeoEntityInput(
        canonical_key=state_ck,
        entity_type="STATE",
        name_en=district_cfg.district.state,
        name_hi="उत्तर प्रदेश" if district_cfg.district.state.lower() == "uttar pradesh" else None,
        external_authority="CONFIG",
        source_reference=source_url,
    )

    hist_set = {a.lower() for a in district_cfg.district.historical_aliases}
    aliases = [
        GeoAliasInput(
            alias_name=al,
            language="hi" if any("\u0900" <= ch <= "\u097f" for ch in al) else "en",
            is_historical=(al.lower() in hist_set),
            source_reference=source_url,
        )
        for al in district_cfg.district.aliases
    ]

    district = GeoEntityInput(
        canonical_key=district_ck,
        entity_type="DISTRICT",
        name_en=district_cfg.district.name,
        name_hi=district_cfg.district.name_hi,
        external_authority="LGD" if district_cfg.district.lgd_code else "CONFIG",
        lgd_code=district_cfg.district.lgd_code,
        external_code=district_cfg.district.lgd_code,
        source_reference=source_url,
        aliases=aliases,
    )

    rels = [
        GeoRelationshipInput(
            from_canonical_key=state_ck,
            to_canonical_key=country_ck,
            relationship_type="ADMINISTRATIVE_PARENT",
            source_reference=source_url,
        ),
        GeoRelationshipInput(
            from_canonical_key=district_ck,
            to_canonical_key=state_ck,
            relationship_type="ADMINISTRATIVE_PARENT",
            source_reference=source_url,
        ),
    ]
    return [country, state, district], rels


def fetch_district_portal_geography(
    district_cfg: DistrictConfig,
    base_url: str,
    include_villages: bool = False,
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """Fetch live geography pages from an approved NIC S3WaaS district portal using SSRF guard."""
    settings = get_settings()
    base = base_url.rstrip("/")
    all_entities, all_rels = build_base_hierarchy_from_config(district_cfg, base)

    targets = [
        ("admin", f"{base}/administrative-setup/"),
        ("blocks", f"{base}/development-block/"),
        ("constituencies", f"{base}/list-of-assembly-constituencies/"),
    ]
    if include_villages:
        targets.append(("villages_index", f"{base}/villages/"))

    headers = {"User-Agent": settings.jandata_user_agent}
    with httpx.Client(headers=headers, timeout=20.0, follow_redirects=True) as client:
        for kind, url in targets:
            validate_outbound_url(url, settings.allowed_domains_list)
            resp = client.get(url)
            resp.raise_for_status()
            if kind == "admin":
                ents, rels = parse_admin_setup_html(resp.text, district_cfg.district.key, url)
            elif kind == "blocks":
                ents, rels = parse_development_blocks_html(resp.text, district_cfg.district.key, url)
            elif kind == "constituencies":
                ents, rels = parse_constituencies_html(resp.text, district_cfg.district.key, url)
            else:
                ents, rels = [], []
                doc = _parse_html(resp.text)
                for row in doc.select("table tr"):
                    cells = row.find_all("td", recursive=False)
                    if len(cells) < 5:
                        continue
                    tehsil_name = re.sub(r"\s+", " ", cells[1].get_text()).strip()
                    links = [a["href"] for a in cells[4].select("a[href]")]
                    if links and is_valid_place_name(tehsil_name):
                        v_url = links[0]
                        validate_outbound_url(v_url, settings.allowed_domains_list)
                        v_resp = client.get(v_url)
                        v_resp.raise_for_status()
                        v_ents, v_rels = parse_tehsil_villages_html(
                            v_resp.text, district_cfg.district.key, tehsil_name, v_url
                        )
                        ents.extend(v_ents)
                        rels.extend(v_rels)

            all_entities.extend(ents)
            all_rels.extend(rels)

    return all_entities, all_rels
