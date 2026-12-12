import uuid
from datetime import date
from typing import Optional

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
    Uuid,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.app.core.database import Base, TimestampMixin

JSONVariant = JSON().with_variant(JSONB(), "postgresql")


class GeographicEntity(Base, TimestampMixin):
    __tablename__ = "geographic_entities"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    external_authority: Mapped[str] = mapped_column(String(64), nullable=False)
    external_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    lgd_code: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    name_en: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    name_hi: Mapped[Optional[str]] = mapped_column(String(255), nullable=True, index=True)
    canonical_key: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    retirement_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_reference: Mapped[str] = mapped_column(Text, nullable=False)
    verification_status: Mapped[str] = mapped_column(String(32), default="VERIFIED", nullable=False)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONVariant, nullable=True)

    aliases: Mapped[list["GeographicAlias"]] = relationship(
        back_populates="entity", cascade="all, delete-orphan"
    )
    external_identifiers: Mapped[list["ExternalIdentifier"]] = relationship(
        back_populates="entity", cascade="all, delete-orphan"
    )
    boundaries: Mapped[list["GeographicBoundary"]] = relationship(
        back_populates="entity", cascade="all, delete-orphan"
    )

    __table_args__ = (
        Index("ix_geo_entities_type_name", "entity_type", "name_en"),
        Index("ix_geo_entities_auth_code", "external_authority", "external_code"),
    )


class GeographicAlias(Base, TimestampMixin):
    __tablename__ = "geographic_aliases"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )
    alias_name: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    normalized_alias: Mapped[str] = mapped_column(String(255), nullable=False, index=True)
    language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_historical: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_reference: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    entity: Mapped["GeographicEntity"] = relationship(back_populates="aliases")

    __table_args__ = (
        UniqueConstraint("entity_id", "normalized_alias", "language", name="uq_geo_alias_norm"),
    )


class GeographicRelationship(Base, TimestampMixin):
    __tablename__ = "geographic_relationships"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    from_entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )
    to_entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )
    relationship_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    effective_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    retirement_date: Mapped[Optional[date]] = mapped_column(Date, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    source_reference: Mapped[str] = mapped_column(Text, nullable=False)

    __table_args__ = (
        UniqueConstraint(
            "from_entity_id", "to_entity_id", "relationship_type", name="uq_geo_rel_edge"
        ),
        Index("ix_geo_rel_to_type", "to_entity_id", "relationship_type"),
    )


class GeographicBoundary(Base, TimestampMixin):
    __tablename__ = "geographic_boundaries"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )
    srid: Mapped[int] = mapped_column(Integer, default=4326, nullable=False)
    geometry_wkt: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    geometry_geojson: Mapped[Optional[dict]] = mapped_column(JSONVariant, nullable=True)
    bbox_min_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bbox_min_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bbox_max_lon: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    bbox_max_lat: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    is_current: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    source_reference: Mapped[str] = mapped_column(Text, nullable=False)

    entity: Mapped["GeographicEntity"] = relationship(back_populates="boundaries")


class ExternalIdentifier(Base, TimestampMixin):
    __tablename__ = "external_identifiers"

    id: Mapped[uuid.UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid.uuid4)
    entity_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True), ForeignKey("geographic_entities.id", ondelete="CASCADE"), nullable=False
    )
    authority: Mapped[str] = mapped_column(String(64), nullable=False)
    identifier_value: Mapped[str] = mapped_column(String(128), nullable=False)
    is_primary: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    source_reference: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    entity: Mapped["GeographicEntity"] = relationship(back_populates="external_identifiers")

    __table_args__ = (
        UniqueConstraint("entity_id", "authority", "identifier_value", name="uq_ext_ident"),
        Index("ix_ext_ident_lookup", "authority", "identifier_value"),
    )
