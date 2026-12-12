import re
import uuid
from dataclasses import dataclass
from typing import Optional

from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.app.models.geography import GeographicAlias, GeographicEntity
from jandata.geolocation.importer import normalize_geo_text


@dataclass
class ResolvedLocationMatch:
    entity_id: uuid.UUID
    canonical_key: str
    entity_type: str
    name_en: str
    certainty: str  # VERIFIED_EXACT | VERIFIED_PARENT_FALLBACK | AMBIGUOUS_NEEDS_REVIEW
    raw_mention: str


TYPE_PRIORITY = {
    "VILLAGE": 1,
    "WARD": 2,
    "LOCALITY": 3,
    "GRAM_PANCHAYAT": 4,
    "BLOCK": 5,
    "TEHSIL": 6,
    "ULB": 7,
    "ASSEMBLY_CONSTITUENCY": 8,
    "PARLIAMENTARY_CONSTITUENCY": 9,
    "DISTRICT": 10,
}


class GeographyMentionResolver:
    """Resolve geographic mentions in Hindi/English civic texts to verified GeographicEntity rows."""

    def __init__(self, db: Session):
        self.db = db
        self._index: dict[str, list[GeographicEntity]] = {}
        self._load_index()

    def _load_index(self) -> None:
        entities = list(
            self.db.scalars(
                select(GeographicEntity).where(GeographicEntity.entity_type.in_(TYPE_PRIORITY.keys()))
            )
        )
        by_id = {e.id: e for e in entities}

        for ent in entities:
            for key in [normalize_geo_text(ent.name_en), normalize_geo_text(ent.name_hi or "")]:
                if len(key) >= 3:
                    self._index.setdefault(key, []).append(ent)

        aliases = list(self.db.scalars(select(GeographicAlias)))
        for al in aliases:
            ent = by_id.get(al.entity_id)
            if ent is None:
                continue
            if len(al.normalized_alias) >= 3:
                bucket = self._index.setdefault(al.normalized_alias, [])
                if all(existing.id != ent.id for existing in bucket):
                    bucket.append(ent)

    def resolve_text(
        self,
        text: str,
        *,
        fallback_district_key: Optional[str] = None,
    ) -> tuple[list[ResolvedLocationMatch], bool]:
        """
        Return resolved geographic matches and whether human review is required due to
        ambiguity or unresolved locations.
        """
        norm_text = f" {normalize_geo_text(text)} "
        matched_by_entity: dict[uuid.UUID, ResolvedLocationMatch] = {}
        needs_review = False

        # Prefer specific sub-district entities over broad district mentions
        # Only scan aliases that are >= 4 chars (or exact Hindi words) to avoid noise
        for alias_norm, entities in self._index.items():
            if len(alias_norm) < 4:
                continue
            if f" {alias_norm} " not in norm_text:
                continue

            if len(entities) == 1:
                ent = entities[0]
                matched_by_entity[ent.id] = ResolvedLocationMatch(
                    entity_id=ent.id,
                    canonical_key=ent.canonical_key,
                    entity_type=ent.entity_type,
                    name_en=ent.name_en,
                    certainty="VERIFIED_EXACT",
                    raw_mention=alias_norm,
                )
            else:
                # Multiple geographic entities share this name (e.g., duplicate village names across tehsils)
                types = {e.entity_type for e in entities}
                if "DISTRICT" in types and len(entities) == 1:
                    continue
                needs_review = True
                # Sort deterministically by type priority, attach as ambiguous candidate
                sorted_ents = sorted(entities, key=lambda e: TYPE_PRIORITY.get(e.entity_type, 99))
                top = sorted_ents[0]
                matched_by_entity[top.id] = ResolvedLocationMatch(
                    entity_id=top.id,
                    canonical_key=top.canonical_key,
                    entity_type=top.entity_type,
                    name_en=top.name_en,
                    certainty="AMBIGUOUS_NEEDS_REVIEW",
                    raw_mention=alias_norm,
                )

        # Remove district fallback duplicate if more specific sub-district entity already matched
        specific = [m for m in matched_by_entity.values() if m.entity_type != "DISTRICT"]
        if specific:
            specific.sort(key=lambda m: TYPE_PRIORITY.get(m.entity_type, 99))
            return specific, needs_review

        if matched_by_entity:
            return list(matched_by_entity.values()), needs_review

        # Fallback to district entity if source coverage is known (e.g., prayagraj.nic.in)
        if fallback_district_key:
            dist = self.db.scalar(
                select(GeographicEntity).where(
                    GeographicEntity.canonical_key == f"district:{fallback_district_key}"
                )
            )
            if dist is not None:
                return [
                    ResolvedLocationMatch(
                        entity_id=dist.id,
                        canonical_key=dist.canonical_key,
                        entity_type=dist.entity_type,
                        name_en=dist.name_en,
                        certainty="VERIFIED_PARENT_FALLBACK",
                        raw_mention=fallback_district_key,
                    )
                ], False

        return [], True
