"""Migration 002 — authority directory and web-cache tables

(Migration 61ca3291efe0 was previously empty; it has been replaced with the
authority + cache tables that were originally missing from the migration chain.)

Tables created:
  - authorities   : Government authority directory (state/district search)
  - cached_pages  : Web crawler cache for legal resource pages

Why these were a separate migration:
  - authorities and cached_pages are read-heavy reference data, not user-owned.
  - They can be populated independently (e.g., seeded from a CSV or crawler)
    without blocking user-facing feature migrations.

Revision ID: 61ca3291efe0
Revises: b43a0043ee99
Create Date: 2026-07-10 21:28:19.224585
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "61ca3291efe0"
down_revision: Union[str, None] = "b43a0043ee99"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ── authorities ─────────────────────────────────────────────────
    op.create_table(
        "authorities",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("type", sa.String(50), nullable=False),
        sa.Column("department", sa.String(255), nullable=True),
        sa.Column("state", sa.String(100), nullable=False),
        sa.Column("district", sa.String(100), nullable=False),
        sa.Column("city", sa.String(100), nullable=True),
        sa.Column("address", sa.Text(), nullable=True),
        sa.Column("pincode", sa.String(10), nullable=True),
        sa.Column("phone", sa.String(50), nullable=True),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("website", sa.String(255), nullable=True),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column("operating_hours", sa.Text(), nullable=True),
        sa.Column("jurisdiction", sa.Text(), nullable=True),
        sa.Column("extra_data", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column(
            "created_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="authorities_pkey"),
    )
    op.create_index("ix_authorities_name", "authorities", ["name"])
    op.create_index("ix_authorities_state", "authorities", ["state"])
    op.create_index("ix_authorities_district", "authorities", ["district"])
    op.create_index("ix_authorities_state_district", "authorities", ["state", "district"])
    op.create_index("ix_authorities_type_state", "authorities", ["type", "state"])

    # ── cached_pages ────────────────────────────────────────────────
    op.create_table(
        "cached_pages",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("url", sa.String(500), nullable=False),
        sa.Column("title", sa.String(500), nullable=True),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("content_hash", sa.String(64), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=True),
        sa.Column(
            "last_crawled_at",
            postgresql.TIMESTAMP(timezone=True),
            nullable=False,
        ),
        sa.Column("expires_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("is_valid", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("domain", sa.String(255), nullable=True),
        sa.Column("extra_data", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column(
            "created_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "updated_at",
            postgresql.TIMESTAMP(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id", name="cached_pages_pkey"),
        sa.UniqueConstraint("url", name="cached_pages_url_key"),
    )
    op.create_index("ix_cached_pages_url", "cached_pages", ["url"], unique=True)
    op.create_index("ix_cached_pages_content_hash", "cached_pages", ["content_hash"])
    op.create_index("ix_cached_pages_domain", "cached_pages", ["domain"])
    op.create_index("ix_cached_pages_url_hash", "cached_pages", ["url", "content_hash"])
    op.create_index("ix_cached_pages_domain_valid", "cached_pages", ["domain", "is_valid"])
    op.create_index("ix_cached_pages_expires_at", "cached_pages", ["expires_at"])


def downgrade() -> None:
    op.drop_table("cached_pages")
    op.drop_table("authorities")