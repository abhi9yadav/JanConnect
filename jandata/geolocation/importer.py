import hashlib
import re
import unicodedata
import uuid
from dataclasses import dataclass, field
from datetime import date
from difflib import SequenceMatcher
from typing import Optional

from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from backend.app.models.community import Community
from backend.app.models.geography import (
    ExternalIdentifier,
    GeographicAlias,
    GeographicEntity,
    GeographicRelationship,
)

COMMUNITY_ELIGIBLE_TYPES = {
    "DISTRICT",
    "BLOCK",
    "GRAM_PANCHAYAT",
    "VILLAGE",
    "ULB",
    "WARD",
    "PARLIAMENTARY_CONSTITUENCY",
    "ASSEMBLY_CONSTITUENCY",
}


def normalize_geo_text(text: str) -> str:
    """Normalize English/Hindi names for deduplicated alias matching."""
    cleaned = unicodedata.normalize("NFKC", text).strip().lower()
    cleaned = re.sub(r"[\s\-_/.,]+", " ", cleaned)
    return cleaned.strip()


def slugify_geo(text: str) -> str:
    ascii_ish = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if ascii_ish:
        return ascii_ish
    digest = hashlib.sha1(text.strip().encode("utf-8")).hexdigest()[:10]
    return f"geo-{digest}"


@dataclass
class GeoAliasInput:
    alias_name: str
    language: str = "en"
    is_primary: bool = False
    is_historical: bool = False
    source_reference: Optional[str] = None


@dataclass
class GeoIdentifierInput:
    authority: str
    identifier_value: str
    is_primary: bool = False
    source_reference: Optional[str] = None


@dataclass
class GeoEntityInput:
    canonical_key: str
    entity_type: str
    name_en: str
    external_authority: str
    source_reference: str
    name_hi: Optional[str] = None
    external_code: Optional[str] = None
    lgd_code: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    effective_date: Optional[date] = None
    retirement_date: Optional[date] = None
    is_active: bool = True
    verification_status: str = "VERIFIED"
    metadata_json: Optional[dict] = None
    aliases: list[GeoAliasInput] = field(default_factory=list)
    identifiers: list[GeoIdentifierInput] = field(default_factory=list)


@dataclass
class GeoRelationshipInput:
    from_canonical_key: str
    to_canonical_key: str
    relationship_type: str
    source_reference: str
    confidence: float = 1.0
    effective_date: Optional[date] = None
    retirement_date: Optional[date] = None


@dataclass
class GeoImportSummary:
    entities_created: int = 0
    entities_updated: int = 0
    aliases_added: int = 0
    identifiers_added: int = 0
    relationships_created: int = 0
    communities_created: int = 0


class GeographicMasterImporter:
    """Idempotent importer for non-hierarchical administrative & electoral geography."""

    def __init__(self, db: Session, auto_create_communities: bool = True):
        self.db = db
        self.auto_create_communities = auto_create_communities

    def upsert_entity(self, item: GeoEntityInput) -> tuple[GeographicEntity, bool]:
        existing = self.db.scalar(
            select(GeographicEntity).where(GeographicEntity.canonical_key == item.canonical_key)
        )
        created = False
        if existing is None:
            existing = GeographicEntity(
                canonical_key=item.canonical_key,
                entity_type=item.entity_type,
                name_en=item.name_en,
                name_hi=item.name_hi,
                external_authority=item.external_authority,
                external_code=item.external_code,
                lgd_code=item.lgd_code,
                latitude=item.latitude,
                longitude=item.longitude,
                effective_date=item.effective_date,
                retirement_date=item.retirement_date,
                is_active=item.is_active,
                source_reference=item.source_reference,
                verification_status=item.verification_status,
                metadata_json=item.metadata_json,
            )
            self.db.add(existing)
            self.db.flush()
            created = True
        else:
            existing.entity_type = item.entity_type
            existing.name_en = item.name_en
            if item.name_hi:
                existing.name_hi = item.name_hi
            if item.external_code:
                existing.external_code = item.external_code
            if item.lgd_code:
                existing.lgd_code = item.lgd_code
            if item.latitude is not None:
                existing.latitude = item.latitude
            if item.longitude is not None:
                existing.longitude = item.longitude
            existing.is_active = item.is_active
            existing.source_reference = item.source_reference
            existing.verification_status = item.verification_status
            if item.metadata_json:
                merged = dict(existing.metadata_json or {})
                merged.update(item.metadata_json)
                existing.metadata_json = merged
            self.db.flush()

        return existing, created

    def ensure_alias(self, entity: GeographicEntity, alias: GeoAliasInput) -> bool:
        norm = normalize_geo_text(alias.alias_name)
        if not norm:
            return False
        existing = self.db.scalar(
            select(GeographicAlias).where(
                GeographicAlias.entity_id == entity.id,
                GeographicAlias.normalized_alias == norm,
                GeographicAlias.language == alias.language,
            )
        )
        if existing is not None:
            return False
        self.db.add(
            GeographicAlias(
                entity_id=entity.id,
                alias_name=alias.alias_name.strip(),
                normalized_alias=norm,
                language=alias.language,
                is_primary=alias.is_primary,
                is_historical=alias.is_historical,
                source_reference=alias.source_reference,
            )
        )
        self.db.flush()
        return True

    def ensure_identifier(self, entity: GeographicEntity, ident: GeoIdentifierInput) -> bool:
        existing = self.db.scalar(
            select(ExternalIdentifier).where(
                ExternalIdentifier.entity_id == entity.id,
                ExternalIdentifier.authority == ident.authority,
                ExternalIdentifier.identifier_value == ident.identifier_value,
            )
        )
        if existing is not None:
            return False
        self.db.add(
            ExternalIdentifier(
                entity_id=entity.id,
                authority=ident.authority,
                identifier_value=ident.identifier_value,
                is_primary=ident.is_primary,
                source_reference=ident.source_reference,
            )
        )
        self.db.flush()
        return True

    def ensure_community(self, entity: GeographicEntity) -> bool:
        if not self.auto_create_communities:
            return False
        if entity.entity_type not in COMMUNITY_ELIGIBLE_TYPES:
            return False
        if entity.verification_status != "VERIFIED":
            return False

        existing = self.db.scalar(select(Community).where(Community.entity_id == entity.id))
        if existing is not None:
            return False

        base_slug = slugify_geo(f"{entity.entity_type.lower()}-{entity.canonical_key.replace(':', '-')}")
        slug = base_slug
        suffix = 1
        while self.db.scalar(select(Community).where(Community.slug == slug)) is not None:
            slug = f"{base_slug}-{suffix}"
            suffix += 1

        self.db.add(
            Community(
                entity_id=entity.id,
                slug=slug,
                name_en=entity.name_en,
                name_hi=entity.name_hi,
                community_type=entity.entity_type,
                description=f"Civic community for {entity.name_en} ({entity.entity_type.replace('_', ' ').title()}).",
                is_active=entity.is_active,
            )
        )
        self.db.flush()
        return True

    def ensure_relationship(
        self,
        rel: GeoRelationshipInput,
        key_map: dict[str, GeographicEntity],
    ) -> bool:
        src = key_map.get(rel.from_canonical_key) or self.db.scalar(
            select(GeographicEntity).where(GeographicEntity.canonical_key == rel.from_canonical_key)
        )
        dst = key_map.get(rel.to_canonical_key) or self.db.scalar(
            select(GeographicEntity).where(GeographicEntity.canonical_key == rel.to_canonical_key)
        )
        if src is None or dst is None:
            return False

        existing = self.db.scalar(
            select(GeographicRelationship).where(
                GeographicRelationship.from_entity_id == src.id,
                GeographicRelationship.to_entity_id == dst.id,
                GeographicRelationship.relationship_type == rel.relationship_type,
            )
        )
        if existing is not None:
            return False

        self.db.add(
            GeographicRelationship(
                from_entity_id=src.id,
                to_entity_id=dst.id,
                relationship_type=rel.relationship_type,
                effective_date=rel.effective_date,
                retirement_date=rel.retirement_date,
                confidence=rel.confidence,
                source_reference=rel.source_reference,
            )
        )
        self.db.flush()
        return True

    def import_batch(
        self,
        entities: list[GeoEntityInput],
        relationships: list[GeoRelationshipInput],
    ) -> GeoImportSummary:
        summary = GeoImportSummary()
        key_map: dict[str, GeographicEntity] = {}

        for item in entities:
            entity, created = self.upsert_entity(item)
            key_map[item.canonical_key] = entity
            if created:
                summary.entities_created += 1
            else:
                summary.entities_updated += 1

            # Always ensure primary English and Hindi names are indexed as searchable aliases
            all_aliases = list(item.aliases)
            all_aliases.append(
                GeoAliasInput(
                    alias_name=item.name_en,
                    language="en",
                    is_primary=True,
                    source_reference=item.source_reference,
                )
            )
            if item.name_hi:
                all_aliases.append(
                    GeoAliasInput(
                        alias_name=item.name_hi,
                        language="hi",
                        is_primary=True,
                        source_reference=item.source_reference,
                    )
                )

            for al in all_aliases:
                if self.ensure_alias(entity, al):
                    self.db.flush()
                    summary.aliases_added += 1

            all_idents = list(item.identifiers)
            if item.lgd_code:
                all_idents.append(
                    GeoIdentifierInput(
                        authority="LGD",
                        identifier_value=item.lgd_code,
                        is_primary=True,
                        source_reference=item.source_reference,
                    )
                )
            if item.external_code and not (
                item.external_authority == "LGD" and item.external_code == item.lgd_code
            ):
                all_idents.append(
                    GeoIdentifierInput(
                        authority=item.external_authority,
                        identifier_value=item.external_code,
                        is_primary=not bool(item.lgd_code),
                        source_reference=item.source_reference,
                    )
                )

            for ident in all_idents:
                if self.ensure_identifier(entity, ident):
                    self.db.flush()
                    summary.identifiers_added += 1

            if self.ensure_community(entity):
                self.db.flush()
                summary.communities_created += 1

        self.db.flush()

        for rel in relationships:
            if self.ensure_relationship(rel, key_map):
                self.db.flush()
                summary.relationships_created += 1

        self.db.flush()
        return summary


def search_geographic_entities(
    db: Session,
    query: str,
    entity_type: Optional[str] = None,
    limit: int = 20,
) -> list[GeographicEntity]:
    """Search geographic entities across English, Hindi, historical aliases, and fuzzy similarity."""
    norm = normalize_geo_text(query)
    if not norm:
        return []

    stmt = (
        select(GeographicEntity)
        .outerjoin(GeographicAlias, GeographicAlias.entity_id == GeographicEntity.id)
        .where(
            or_(
                GeographicEntity.name_en.ilike(f"%{norm}%"),
                GeographicEntity.name_hi.ilike(f"%{query.strip()}%"),
                GeographicAlias.normalized_alias.ilike(f"%{norm}%"),
                GeographicEntity.lgd_code == query.strip(),
            )
        )
    )
    if entity_type:
        stmt = stmt.where(GeographicEntity.entity_type == entity_type)

    candidates = list(db.scalars(stmt.distinct().limit(limit * 3)))
    if candidates:
        return candidates[:limit]

    # Fuzzy fallback for spelling variations (e.g., Prayagraj/Prayagaraj, Karchana/Karchhana)
    all_stmt = select(GeographicEntity)
    if entity_type:
        all_stmt = all_stmt.where(GeographicEntity.entity_type == entity_type)
    scored: list[tuple[float, GeographicEntity]] = []
    for ent in db.scalars(all_stmt):
        best = SequenceMatcher(None, norm, normalize_geo_text(ent.name_en)).ratio()
        if ent.name_hi:
            best = max(best, SequenceMatcher(None, query.strip(), ent.name_hi).ratio())
        for al in ent.aliases:
            best = max(best, SequenceMatcher(None, norm, al.normalized_alias).ratio())
        if best >= 0.62:
            scored.append((best, ent))
    scored.sort(key=lambda x: x[0], reverse=True)
    return [ent for _, ent in scored[:limit]]


def get_descendant_entity_ids(
    db: Session,
    root_entity_id: uuid.UUID,
    max_depth: int = 5,
) -> list[uuid.UUID]:
    """Return root_entity_id plus all child entities linked via ADMINISTRATIVE_PARENT / CONTAINED_IN."""
    visited: set[uuid.UUID] = {root_entity_id}
    frontier: set[uuid.UUID] = {root_entity_id}

    for _ in range(max_depth):
        if not frontier:
            break
        child_ids = set(
            db.scalars(
                select(GeographicRelationship.from_entity_id).where(
                    GeographicRelationship.to_entity_id.in_(frontier),
                    GeographicRelationship.relationship_type.in_(
                        ["ADMINISTRATIVE_PARENT", "CONTAINED_IN", "ELECTORAL_OVERLAP"]
                    ),
                )
            )
        )
        new_nodes = child_ids - visited
        visited.update(new_nodes)
        frontier = new_nodes

    return list(visited)
