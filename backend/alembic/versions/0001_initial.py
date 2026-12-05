"""İlk şema: glasses, reviews, recommendation_rules

Revision ID: 0001_initial
Revises:
Create Date: 2026-12-05
"""

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0001_initial"
down_revision = None
branch_labels = None
depends_on = None


def _timestamps() -> list[sa.Column]:
    return [
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "glasses",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("slug", sa.String(64), nullable=False),
        sa.Column("name", sa.String(100), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("image_path", sa.String(255), nullable=False),
        sa.Column("modes", postgresql.ARRAY(sa.String(8)), nullable=False),
        sa.Column("anchors", postgresql.JSONB(), nullable=False),
        sa.Column("lens", postgresql.JSONB(), nullable=False),
        sa.Column("bridge", sa.Float(), nullable=False),
        sa.Column("rim", postgresql.JSONB(), nullable=False),
        sa.Column("traits", postgresql.JSONB(), nullable=False),
        sa.Column("double_bridge", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("hand_drawn_svg", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("slug", name="uq_glasses_slug"),
    )

    op.create_table(
        "reviews",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("glasses_id", sa.Integer(), sa.ForeignKey("glasses.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("comment", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="ck_reviews_rating_range"),
    )
    op.create_index("ix_reviews_glasses_id", "reviews", ["glasses_id"])

    op.create_table(
        "recommendation_rules",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("key", sa.String(32), nullable=False),
        sa.Column("sort_order", sa.Integer(), nullable=False),
        sa.Column("weight", sa.Float(), nullable=False),
        sa.Column("face_descriptor", sa.String(32), nullable=False),
        sa.Column("descriptor_formula", sa.Text(), nullable=False),
        sa.Column("frame_term_formula", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("positive_face_reason", sa.Text(), nullable=False),
        sa.Column("positive_face_caution", sa.Text(), nullable=False),
        sa.Column("negative_face_reason", sa.Text(), nullable=False),
        sa.Column("negative_face_caution", sa.Text(), nullable=False),
        *_timestamps(),
        sa.UniqueConstraint("key", name="uq_recommendation_rules_key"),
    )


def downgrade() -> None:
    op.drop_table("recommendation_rules")
    op.drop_index("ix_reviews_glasses_id", table_name="reviews")
    op.drop_table("reviews")
    op.drop_table("glasses")
