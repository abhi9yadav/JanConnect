"""postgres_postgis_fts_indexes

Revision ID: 7c3a9f10b214
Revises: 66ea6302df2b
Create Date: 2026-12-04 15:54:00.000000

"""
from typing import Sequence, Union

from alembic import op

revision: str = "7c3a9f10b214"
down_revision: Union[str, None] = "66ea6302df2b"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')
    op.execute("CREATE EXTENSION IF NOT EXISTS postgis")
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    op.execute("CREATE EXTENSION IF NOT EXISTS unaccent")

    # PostGIS spatial column on geographic_boundaries
    op.execute(
        "ALTER TABLE geographic_boundaries "
        "ADD COLUMN IF NOT EXISTS geom geometry(Geometry, 4326)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_geo_boundaries_geom_gist "
        "ON geographic_boundaries USING GIST (geom)"
    )

    # Fuzzy search (pg_trgm) for Hindi/English geographic entities and aliases
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_geo_entities_name_en_trgm "
        "ON geographic_entities USING GIN (name_en gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_geo_entities_name_hi_trgm "
        "ON geographic_entities USING GIN (name_hi gin_trgm_ops)"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_geo_aliases_norm_trgm "
        "ON geographic_aliases USING GIN (normalized_alias gin_trgm_ops)"
    )

    # Full-Text Search & trigram indexes for civic records
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_dev_projects_fts "
        "ON development_projects USING GIN "
        "(to_tsvector('simple', coalesce(project_name, '') || ' ' || coalesce(project_name_hi, '') || ' ' || coalesce(description, '')))"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_gov_notices_fts "
        "ON government_notices USING GIN "
        "(to_tsvector('simple', coalesce(title, '') || ' ' || coalesce(title_hi, '') || ' ' || coalesce(description, '')))"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_gov_schemes_fts "
        "ON government_schemes USING GIN "
        "(to_tsvector('simple', coalesce(name, '') || ' ' || coalesce(name_hi, '') || ' ' || coalesce(summary, '')))"
    )


def downgrade() -> None:
    bind = op.get_bind()
    if bind.dialect.name != "postgresql":
        return

    op.execute("DROP INDEX IF EXISTS ix_gov_schemes_fts")
    op.execute("DROP INDEX IF EXISTS ix_gov_notices_fts")
    op.execute("DROP INDEX IF EXISTS ix_dev_projects_fts")
    op.execute("DROP INDEX IF EXISTS ix_geo_aliases_norm_trgm")
    op.execute("DROP INDEX IF EXISTS ix_geo_entities_name_hi_trgm")
    op.execute("DROP INDEX IF EXISTS ix_geo_entities_name_en_trgm")
    op.execute("DROP INDEX IF EXISTS ix_geo_boundaries_geom_gist")
    op.execute("ALTER TABLE geographic_boundaries DROP COLUMN IF EXISTS geom")
