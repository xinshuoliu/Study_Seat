"""Add user_id to reviews and check-ins (one review per user per spot) and a photos table.

Revision ID: 0002
Revises: 0001
"""
import sqlalchemy as sa
from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    insp = sa.inspect(op.get_bind())
    if "user_id" not in {c["name"] for c in insp.get_columns("reviews")}:
        # Reviews and check-ins made before sign-in existed were test data with no owner. They are deleted
        # (agreed with the project owner) so that user_id can be required from the start.
        op.execute("DELETE FROM reviews")
        op.execute("DELETE FROM checkins")
        with op.batch_alter_table("reviews") as batch:
            batch.add_column(sa.Column("user_id", sa.String(36), nullable=False))
            batch.create_index("ix_reviews_user_id", ["user_id"])
            batch.create_unique_constraint("uq_reviews_spot_user", ["spot_id", "user_id"])
        with op.batch_alter_table("checkins") as batch:
            batch.add_column(sa.Column("user_id", sa.String(36), nullable=False))
            batch.create_index("ix_checkins_user_id", ["user_id"])
    if not insp.has_table("photos"):
        op.create_table(
            "photos",
            sa.Column("id", sa.Integer, primary_key=True),
            sa.Column("spot_id", sa.Integer, sa.ForeignKey("spots.id"), nullable=False),
            sa.Column("user_id", sa.String(36), nullable=False),
            sa.Column("storage_key", sa.String(200), nullable=False),
            sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        )
        op.create_index("ix_photos_spot_id", "photos", ["spot_id"])
        op.create_index("ix_photos_user_id", "photos", ["user_id"])


def downgrade() -> None:
    op.drop_table("photos")
    with op.batch_alter_table("checkins") as batch:
        batch.drop_index("ix_checkins_user_id")
        batch.drop_column("user_id")
    with op.batch_alter_table("reviews") as batch:
        batch.drop_constraint("uq_reviews_spot_user", type_="unique")
        batch.drop_index("ix_reviews_user_id")
        batch.drop_column("user_id")
