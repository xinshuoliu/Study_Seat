"""Baseline: spots, reviews and check-ins as created before migrations existed.

Revision ID: 0001
Revises:
"""
import sqlalchemy as sa
from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The hosted database already has these tables (created at API startup), so only create what is missing.
    insp = sa.inspect(op.get_bind())
    if not insp.has_table("spots"):
        op.create_table(
            "spots",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("name", sa.String(200), nullable=False),
            sa.Column("type", sa.String(30), nullable=False),
            sa.Column("address", sa.String(300)),
            sa.Column("lat", sa.Float),
            sa.Column("lon", sa.Float),
            sa.Column("hours", sa.String(300)),
            sa.Column("osm_id", sa.String(40), unique=True),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_spots_name", "spots", ["name"])
        op.create_index("ix_spots_type", "spots", ["type"])
    if not insp.has_table("reviews"):
        op.create_table(
            "reviews",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("spot_id", sa.Integer, sa.ForeignKey("spots.id"), nullable=False),
            sa.Column("overall", sa.Integer, nullable=False),
            sa.Column("noise", sa.Integer),
            sa.Column("wifi", sa.Integer),
            sa.Column("outlets", sa.Integer),
            sa.Column("seating", sa.Integer),
            sa.Column("comfort", sa.Integer),
            sa.Column("crowding", sa.Integer),
            sa.Column("purchase_required", sa.Boolean),
            sa.Column("tags", sa.JSON, nullable=False),
            sa.Column("text", sa.Text),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_reviews_spot_id", "reviews", ["spot_id"])
    if not insp.has_table("checkins"):
        op.create_table(
            "checkins",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("spot_id", sa.Integer, sa.ForeignKey("spots.id"), nullable=False),
            sa.Column("crowd_level", sa.Integer, nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_checkins_spot_id", "checkins", ["spot_id"])
        op.create_index("ix_checkins_created_at", "checkins", ["created_at"])


def downgrade() -> None:
    op.drop_table("checkins")
    op.drop_table("reviews")
    op.drop_table("spots")
