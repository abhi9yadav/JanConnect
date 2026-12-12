"""Opt-in Expo devices."""
from alembic import op
import sqlalchemy as sa

revision = "b50c4e9a1201"
down_revision = "7c3a9f10b214"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("push_devices",
        sa.Column("token", sa.String(256), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False))
    op.create_index("ix_push_devices_user_id", "push_devices", ["user_id"])


def downgrade():
    op.drop_table("push_devices")
