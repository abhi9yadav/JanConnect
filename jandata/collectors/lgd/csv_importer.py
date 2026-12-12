import csv
from pathlib import Path

from jandata.geolocation.importer import (
    GeoAliasInput,
    GeoEntityInput,
    GeoIdentifierInput,
    GeoRelationshipInput,
    slugify_geo,
)


def parse_lgd_csv(
    csv_path: str | Path,
    source_reference: str = "LGD Authorized CSV Export",
) -> tuple[list[GeoEntityInput], list[GeoRelationshipInput]]:
    """
    Parse an authorized LGD-format CSV file into GeographicEntity and GeographicRelationship inputs.

    Expected columns (case-insensitive, extra columns ignored):
      entity_type, lgd_code, name_en, name_hi, aliases, parent_lgd_code,
      parent_entity_type, relationship_type, census_code
    """
    path = Path(csv_path)
    if not path.exists():
        raise FileNotFoundError(f"LGD CSV not found: {path}")

    entities: list[GeoEntityInput] = []
    relationships: list[GeoRelationshipInput] = []

    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        for row in reader:
            norm_row = {k.strip().lower(): (v.strip() if v is not None else "") for k, v in row.items()}
            entity_type = norm_row.get("entity_type", "").upper()
            name_en = norm_row.get("name_en", "")
            if not entity_type or not name_en:
                continue

            lgd_code = norm_row.get("lgd_code") or None
            census_code = norm_row.get("census_code") or None
            name_hi = norm_row.get("name_hi") or None
            canonical_key = (
                f"lgd:{entity_type.lower()}:{lgd_code}"
                if lgd_code
                else f"lgd:{entity_type.lower()}:{slugify_geo(name_en)}"
            )

            aliases: list[GeoAliasInput] = []
            raw_aliases = norm_row.get("aliases", "")
            for a in [x.strip() for x in raw_aliases.split("|") if x.strip()]:
                is_hi = any("\u0900" <= ch <= "\u097f" for ch in a)
                aliases.append(
                    GeoAliasInput(
                        alias_name=a,
                        language="hi" if is_hi else "en",
                        is_historical=a.lower() in {"allahabad", "इलाहाबाद"},
                        source_reference=source_reference,
                    )
                )

            identifiers: list[GeoIdentifierInput] = []
            if census_code:
                identifiers.append(
                    GeoIdentifierInput(
                        authority="CENSUS_2011",
                        identifier_value=census_code,
                        source_reference=source_reference,
                    )
                )

            entities.append(
                GeoEntityInput(
                    canonical_key=canonical_key,
                    entity_type=entity_type,
                    name_en=name_en,
                    name_hi=name_hi,
                    external_authority="LGD" if lgd_code else "AUTHORIZED_CSV",
                    external_code=lgd_code or census_code,
                    lgd_code=lgd_code,
                    source_reference=source_reference,
                    aliases=aliases,
                    identifiers=identifiers,
                )
            )

            parent_lgd = norm_row.get("parent_lgd_code")
            parent_type = norm_row.get("parent_entity_type", "").upper()
            rel_type = norm_row.get("relationship_type", "ADMINISTRATIVE_PARENT").upper()
            if parent_lgd and parent_type:
                relationships.append(
                    GeoRelationshipInput(
                        from_canonical_key=canonical_key,
                        to_canonical_key=f"lgd:{parent_type.lower()}:{parent_lgd}",
                        relationship_type=rel_type,
                        source_reference=source_reference,
                    )
                )

    return entities, relationships
