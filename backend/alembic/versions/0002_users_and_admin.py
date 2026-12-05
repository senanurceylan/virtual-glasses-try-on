"""Aşama 11: kullanıcılar, oturumlar, favoriler; yorum sahipliği ve gözlük pasife alma

Yalnızca EKLEME yapar: mevcut tablo ve satırlar silinmez ya da değiştirilmez.
- users, user_sessions, favorites tabloları
- reviews.user_id (NULL = eski anonim yorum), reviews.updated_at, kullanıcı başına gözlük başına tek yorum
- glasses.is_active (varsayılan true: mevcut 6 gözlük etkin kalır)

Revision ID: 0002_users_and_admin
Revises: 0001_initial
Create Date: 2026-12-05
"""

import sqlalchemy as sa
from alembic import op

revision = "0002_users_and_admin"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("email", sa.String(254), nullable=False),
        sa.Column("display_name", sa.String(50), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role", sa.String(10), server_default="user", nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("email", name="uq_users_email"),
        sa.CheckConstraint("role IN ('admin', 'user')", name="ck_users_role"),
    )

    op.create_table(
        "user_sessions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("token_hash", sa.String(64), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.UniqueConstraint("token_hash", name="uq_user_sessions_token_hash"),
    )
    op.create_index("ix_user_sessions_user_id", "user_sessions", ["user_id"])

    op.create_table(
        "favorites",
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("glasses_id", sa.Integer(), sa.ForeignKey("glasses.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_favorites_glasses_id", "favorites", ["glasses_id"])

    op.add_column("reviews", sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="SET NULL"), nullable=True))
    op.add_column("reviews", sa.Column("updated_at", sa.DateTime(timezone=True), nullable=True))
    op.create_index("ix_reviews_user_id", "reviews", ["user_id"])
    op.create_index(
        "uq_reviews_user_glasses",
        "reviews",
        ["user_id", "glasses_id"],
        unique=True,
        postgresql_where=sa.text("user_id IS NOT NULL"),
    )

    op.add_column("glasses", sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False))


def downgrade() -> None:
    op.drop_column("glasses", "is_active")
    op.drop_index("uq_reviews_user_glasses", table_name="reviews")
    op.drop_index("ix_reviews_user_id", table_name="reviews")
    op.drop_column("reviews", "updated_at")
    op.drop_column("reviews", "user_id")
    op.drop_index("ix_favorites_glasses_id", table_name="favorites")
    op.drop_table("favorites")
    op.drop_index("ix_user_sessions_user_id", table_name="user_sessions")
    op.drop_table("user_sessions")
    op.drop_table("users")
