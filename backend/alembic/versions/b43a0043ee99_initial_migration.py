"""Initial migration — core tables (users, auth, chat)

Creates foundational tables that every feature depends on.

Tables created:
  - users           : Authentication, profile, account lockout
  - refresh_tokens  : JWT refresh-token management
  - chat_sessions   : Conversation grouping per user
  - chat_messages   : Individual messages within a session

Why these tables exist:
  - users are the primary identity entity; every other table references them.
  - refresh_tokens enables secure JWT rotation without forcing re-login.
  - chat_sessions + chat_messages power the core conversational AI feature.

Why indexes exist:
  - ix_users_email_lower    : Case-insensitive email lookup for login.
  - ix_chat_sessions_*      : Fast query of active sessions per user.
  - ix_refresh_tokens_*     : Efficient token expiry sweeps.

Revision ID: b43a0043ee99
Revises: None
Create Date: 2026-07-10 21:26:09.974149
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "b43a0043ee99"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ─────────────────────────────────────────────────────────────────────
#  Helper: enum create / drop
# ─────────────────────────────────────────────────────────────────────
def _create_enums() -> None:
    """Create enum types used by the core tables."""
    op.execute("CREATE TYPE messagerole AS ENUM ('USER', 'ASSISTANT', 'SYSTEM')")


def _drop_enums() -> None:
    """Drop enum types (safe because CASCADE handles dependent columns)."""
    op.execute("DROP TYPE IF EXISTS messagerole CASCADE")


# ─────────────────────────────────────────────────────────────────────
#  Upgrade
# ─────────────────────────────────────────────────────────────────────
def upgrade() -> None:
    # ── Enums ───────────────────────────────────────────────────────
    _create_enums()

    # ── users ───────────────────────────────────────────────────────
    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("is_verified", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_superuser", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("last_login_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("failed_login_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("locked_until", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("deleted_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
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
        sa.PrimaryKeyConstraint("id", name="users_pkey"),
        sa.UniqueConstraint("email", name="users_email_key"),
    )
    op.create_index("ix_users_email", "users", ["email"], unique=True)
    op.create_index("ix_users_email_lower", "users", [sa.text("LOWER(email)")])
    op.create_index("ix_users_created_at", "users", ["created_at"])
    op.create_index("ix_users_is_active", "users", ["is_active"])

    # ── refresh_tokens ──────────────────────────────────────────────
    op.create_table(
        "refresh_tokens",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("token_hash", sa.String(255), nullable=False),
        sa.Column("expires_at", postgresql.TIMESTAMP(timezone=True), nullable=False),
        sa.Column("revoked_at", postgresql.TIMESTAMP(timezone=True), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(255), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            ondelete="CASCADE", name="refresh_tokens_user_id_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="refresh_tokens_pkey"),
        sa.UniqueConstraint("token_hash", name="refresh_tokens_token_hash_key"),
    )
    op.create_index("ix_refresh_tokens_token_hash", "refresh_tokens", ["token_hash"], unique=True)
    op.create_index("ix_refresh_tokens_expires_at", "refresh_tokens", ["expires_at"])
    op.create_index(
        "ix_refresh_tokens_user_expires",
        "refresh_tokens", ["user_id", "expires_at"],
    )

    # ── chat_sessions ───────────────────────────────────────────────
    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("language", sa.String(10), server_default=sa.text("'en'"), nullable=False),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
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
        sa.ForeignKeyConstraint(
            ["user_id"], ["users.id"],
            ondelete="CASCADE", name="chat_sessions_user_id_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="chat_sessions_pkey"),
    )
    op.create_index("ix_chat_sessions_user_id", "chat_sessions", ["user_id"])
    op.create_index(
        "ix_chat_sessions_user_active",
        "chat_sessions", ["user_id", "is_active"],
    )
    op.create_index("ix_chat_sessions_created_at", "chat_sessions", ["created_at"])

    # ── chat_messages ───────────────────────────────────────────────
    op.create_table(
        "chat_messages",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("session_id", sa.UUID(), nullable=False),
        sa.Column(
            "role",
            sa.Enum("USER", "ASSISTANT", "SYSTEM", name="messagerole"),
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("citations", postgresql.JSONB(astext_type=sa.Text()), server_default=sa.text("'[]'::jsonb"), nullable=True),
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
        sa.ForeignKeyConstraint(
            ["session_id"], ["chat_sessions.id"],
            ondelete="CASCADE", name="chat_messages_session_id_fkey",
        ),
        sa.PrimaryKeyConstraint("id", name="chat_messages_pkey"),
    )
    op.create_index("ix_chat_messages_session_id", "chat_messages", ["session_id"])
    op.create_index(
        "ix_chat_messages_session_created",
        "chat_messages", ["session_id", "created_at"],
    )
    op.create_index("ix_chat_messages_role", "chat_messages", ["role"])

# ─────────────────────────────────────────────────────────────────────
#  Downgrade
# ─────────────────────────────────────────────────────────────────────
def downgrade() -> None:
    # Drop tables in reverse dependency order
    op.drop_table("chat_messages")
    op.drop_table("chat_sessions")
    op.drop_table("refresh_tokens")
    op.drop_table("users")
    _drop_enums()
