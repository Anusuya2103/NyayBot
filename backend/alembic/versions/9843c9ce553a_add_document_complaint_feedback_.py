"""Add Document, Complaint, Feedback, Bookmark, and Analytics models

Creates feature tables built on top of the core schema (users, chat).

Tables created:
  - documents            : Uploaded legal documents with processing pipeline
  - document_chunks      : RAG chunks extracted from documents with embeddings
  - complaints           : Drafted legal complaints with tracking
  - complaint_templates  : Pre-defined complaint templates with placeholders
  - feedback             : User feedback on AI responses (thumbs up/down, report)
  - bookmarks            : Saved items (messages, sessions, documents, complaints)
  - analytics            : Raw event stream for user interactions
  - daily_stats          : Aggregated daily usage statistics
  - llm_usage            : Per-request LLM token usage and cost tracking

Why these tables exist:
  - documents + chunks enable legal document RAG (Retrieval Augmented Generation).
  - complaints allow users to draft structured legal complaints.
  - feedback collects signal for response quality improvement.
  - bookmarks let users save important items.
  - analytics / daily_stats / llm_usage power dashboards and cost monitoring.

Why indexes exist:
  - ix_documents_user_status      : Quick filter by user + pipeline status.
  - ix_complaints_user_status     : User's complaint list filtered by status.
  - ix_feedback_message           : Lookup feedback for a specific AI response.
  - ix_analytics_event_type       : Time-series queries on event streams.
  - ix_llm_usage_user             : Cost aggregation per user over time.
  - ix_daily_stats_date           : De-duplicated daily rollup.
  - Composite indexes avoid sequential scans on the most common query patterns.

Column naming convention:
  - ``metadata`` is a reserved keyword in SQLAlchemy; non-reserved names like
    ``doc_metadata``, ``chunk_metadata``, ``feedback_metadata``, and
    ``bookmark_metadata`` are used in the models.  The migration matches
    these model column names exactly.

Revision ID: 9843c9ce553a
Revises: 61ca3291efe0
Create Date: 2026-07-15 20:59:45.863194
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

# revision identifiers, used by Alembic.
revision: str = "9843c9ce553a"
down_revision: Union[str, Sequence[str], None] = "61ca3291efe0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# ─────────────────────────────────────────────────────────────────────
#  Helpers
# ─────────────────────────────────────────────────────────────────────
def _create_enums() -> None:
    op.execute("CREATE TYPE documenttype AS ENUM ('pdf','docx','txt','image','other')")
    op.execute("CREATE TYPE documentstatus AS ENUM ('pending','processing','completed','failed')")
    op.execute("CREATE TYPE complainttype AS ENUM "
               "('consumer','cyber_crime','property','women_safety','employment',"
               "'police','rti','court_petition','other')")
    op.execute("CREATE TYPE complaintstatus AS ENUM "
               "('draft','pending','filed','under_review','resolved','closed')")
    op.execute("CREATE TYPE feedbacktype AS ENUM ('thumbs_up','thumbs_down','report','suggestion')")
    op.execute("CREATE TYPE bookmarktype AS ENUM ('message','session','document','complaint')")
    op.execute("CREATE TYPE eventtype AS ENUM "
               "('chat_message','voice_input','document_upload','document_view',"
               "'complaint_create','complaint_export','search','login','logout',"
               "'signup','feedback','bookmark','error')")


def _drop_enums() -> None:
    op.execute("DROP TYPE IF EXISTS eventtype CASCADE")
    op.execute("DROP TYPE IF EXISTS bookmarktype CASCADE")
    op.execute("DROP TYPE IF EXISTS feedbacktype CASCADE")
    op.execute("DROP TYPE IF EXISTS complaintstatus CASCADE")
    op.execute("DROP TYPE IF EXISTS complainttype CASCADE")
    op.execute("DROP TYPE IF EXISTS documentstatus CASCADE")
    op.execute("DROP TYPE IF EXISTS documenttype CASCADE")


# ─────────────────────────────────────────────────────────────────────
#  Upgrade
# ─────────────────────────────────────────────────────────────────────
def upgrade() -> None:
    _create_enums()

    # ── documents ─────────────────────────────────────────────────
    op.create_table(
        "documents",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("file_type",
                   sa.Enum("pdf", "docx", "txt", "image", "other", name="documenttype"),
                   nullable=False),
        sa.Column("file_size", sa.Integer(), nullable=True),
        sa.Column("file_path", sa.String(512), nullable=False),
        sa.Column("file_url", sa.String(512), nullable=True),
        sa.Column("status",
                   sa.Enum("pending", "processing", "completed", "failed", name="documentstatus"),
                   server_default=sa.text("'pending'::documentstatus"), nullable=False),
        sa.Column("processing_error", sa.Text(), nullable=True),
        sa.Column("content", sa.Text(), nullable=True),
        sa.Column("summary", sa.Text(), nullable=True),
        # NOTE: model column is doc_metadata (avoiding reserved keyword 'metadata')
        sa.Column("doc_metadata",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column("embedding_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("is_indexed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("version", sa.Integer(), server_default=sa.text("1"), nullable=False),
        sa.Column("parent_document_id", sa.UUID(), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                 ondelete="CASCADE", name="documents_user_id_fkey"),
        sa.ForeignKeyConstraint(["parent_document_id"], ["documents.id"],
                                 name="documents_parent_document_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="documents_pkey"),
    )
    op.create_index("ix_documents_user_status", "documents", ["user_id", "status"])
    op.create_index("ix_documents_created_at", "documents", ["created_at"])
    op.create_index("ix_documents_file_type", "documents", ["file_type"])

    # ── document_chunks ────────────────────────────────────────────
    op.create_table(
        "document_chunks",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=False),
        sa.Column("chunk_index", sa.Integer(), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("embedding",
                   postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("page_number", sa.Integer(), nullable=True),
        sa.Column("section", sa.String(255), nullable=True),
        # NOTE: model column is chunk_metadata
        sa.Column("chunk_metadata",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column("token_count", sa.Integer(), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"],
                                 ondelete="CASCADE", name="document_chunks_document_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="document_chunks_pkey"),
    )
    op.create_index("ix_document_chunks_document_index",
                    "document_chunks", ["document_id", "chunk_index"])
    op.create_index("ix_document_chunks_created_at", "document_chunks", ["created_at"])

    # ── complaints ─────────────────────────────────────────────────
    op.create_table(
        "complaints",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("complaint_type",
                   sa.Enum("consumer", "cyber_crime", "property", "women_safety",
                           "employment", "police", "rti", "court_petition", "other",
                           name="complainttype"),
                   nullable=False),
        sa.Column("title", sa.String(255), nullable=False),
        sa.Column("status",
                   sa.Enum("draft", "pending", "filed", "under_review", "resolved", "closed",
                           name="complaintstatus"),
                   server_default=sa.text("'draft'::complaintstatus"), nullable=False),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("template_used", sa.String(100), nullable=True),
        sa.Column("respondent_name", sa.String(255), nullable=True),
        sa.Column("respondent_address", sa.Text(), nullable=True),
        sa.Column("incident_date", sa.String(50), nullable=True),
        sa.Column("incident_location", sa.String(255), nullable=True),
        sa.Column("amount_involved", sa.String(100), nullable=True),
        sa.Column("additional_details",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column("pdf_path", sa.String(512), nullable=True),
        sa.Column("docx_path", sa.String(512), nullable=True),
        sa.Column("filed_date", sa.String(50), nullable=True),
        sa.Column("reference_number", sa.String(100), nullable=True),
        sa.Column("follow_up_date", sa.String(50), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                 ondelete="CASCADE", name="complaints_user_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="complaints_pkey"),
        sa.UniqueConstraint("reference_number", name="complaints_reference_number_key"),
    )
    op.create_index("ix_complaints_user_status", "complaints", ["user_id", "status"])
    op.create_index("ix_complaints_type", "complaints", ["complaint_type"])
    op.create_index("ix_complaints_created_at", "complaints", ["created_at"])

    # ── complaint_templates ────────────────────────────────────────
    op.create_table(
        "complaint_templates",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("complaint_type",
                   sa.Enum("consumer", "cyber_crime", "property", "women_safety",
                           "employment", "police", "rti", "court_petition", "other",
                           name="complainttype"),
                   nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("template_content", sa.Text(), nullable=False),
        sa.Column("placeholders",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'[]'::jsonb"), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=True),
        sa.Column("is_active", sa.Boolean(), server_default=sa.text("true"), nullable=False),
        sa.Column("version", sa.String(20), server_default=sa.text("'1.0'"), nullable=False),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="complaint_templates_pkey"),
    )
    op.create_index("ix_complaint_templates_type", "complaint_templates", ["complaint_type"])
    op.create_index("ix_complaint_templates_active", "complaint_templates", ["is_active"])

    # ── feedback ───────────────────────────────────────────────────
    op.create_table(
        "feedback",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("message_id", sa.UUID(), nullable=True),
        sa.Column("session_id", sa.UUID(), nullable=True),
        sa.Column("feedback_type",
                   sa.Enum("thumbs_up", "thumbs_down", "report", "suggestion", name="feedbacktype"),
                   nullable=False),
        sa.Column("rating", sa.Integer(), nullable=True),
        sa.Column("comment", sa.Text(), nullable=True),
        sa.Column("reason", sa.String(255), nullable=True),
        sa.Column("user_input", sa.Text(), nullable=True),
        sa.Column("ai_response", sa.Text(), nullable=True),
        # NOTE: model column is feedback_metadata
        sa.Column("feedback_metadata",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column("is_reviewed", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("reviewed_by", sa.UUID(), nullable=True),
        sa.Column("reviewed_at", sa.String(50), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                 ondelete="CASCADE", name="feedback_user_id_fkey"),
        sa.ForeignKeyConstraint(["message_id"], ["chat_messages.id"],
                                 ondelete="CASCADE", name="feedback_message_id_fkey"),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.id"],
                                 ondelete="CASCADE", name="feedback_session_id_fkey"),
        sa.ForeignKeyConstraint(["reviewed_by"], ["users.id"],
                                 name="feedback_reviewed_by_fkey"),
        sa.PrimaryKeyConstraint("id", name="feedback_pkey"),
    )
    op.create_index("ix_feedback_user_type", "feedback", ["user_id", "feedback_type"])
    op.create_index("ix_feedback_message", "feedback", ["message_id"])
    op.create_index("ix_feedback_created_at", "feedback", ["created_at"])
    op.create_index("ix_feedback_reviewed", "feedback", ["is_reviewed"])

    # ── bookmarks ──────────────────────────────────────────────────
    op.create_table(
        "bookmarks",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("bookmark_type",
                   sa.Enum("message", "session", "document", "complaint", name="bookmarktype"),
                   nullable=False),
        sa.Column("message_id", sa.UUID(), nullable=True),
        sa.Column("session_id", sa.UUID(), nullable=True),
        sa.Column("document_id", sa.UUID(), nullable=True),
        sa.Column("complaint_id", sa.UUID(), nullable=True),
        sa.Column("title", sa.String(255), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.Column("tags",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'[]'::jsonb"), nullable=True),
        sa.Column("is_pinned", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        sa.Column("is_shared", sa.Boolean(), server_default=sa.text("false"), nullable=False),
        # NOTE: model column is bookmark_metadata
        sa.Column("bookmark_metadata",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                 ondelete="CASCADE", name="bookmarks_user_id_fkey"),
        sa.ForeignKeyConstraint(["message_id"], ["chat_messages.id"],
                                 ondelete="CASCADE", name="bookmarks_message_id_fkey"),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.id"],
                                 ondelete="CASCADE", name="bookmarks_session_id_fkey"),
        sa.ForeignKeyConstraint(["document_id"], ["documents.id"],
                                 ondelete="CASCADE", name="bookmarks_document_id_fkey"),
        sa.ForeignKeyConstraint(["complaint_id"], ["complaints.id"],
                                 ondelete="CASCADE", name="bookmarks_complaint_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="bookmarks_pkey"),
    )
    op.create_index("ix_bookmarks_user_type", "bookmarks", ["user_id", "bookmark_type"])
    op.create_index("ix_bookmarks_user_pinned", "bookmarks", ["user_id", "is_pinned"])
    op.create_index("ix_bookmarks_created_at", "bookmarks", ["created_at"])

    # ── analytics ──────────────────────────────────────────────────
    op.create_table(
        "analytics",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("event_type",
                   sa.Enum("chat_message", "voice_input", "document_upload", "document_view",
                           "complaint_create", "complaint_export", "search", "login",
                           "logout", "signup", "feedback", "bookmark", "error",
                           name="eventtype"),
                   nullable=False),
        sa.Column("event_data",
                   postgresql.JSONB(astext_type=sa.Text()),
                   server_default=sa.text("'{}'::jsonb"), nullable=True),
        sa.Column("session_id", sa.UUID(), nullable=True),
        sa.Column("ip_address", sa.String(45), nullable=True),
        sa.Column("user_agent", sa.String(512), nullable=True),
        sa.Column("device_type", sa.String(50), nullable=True),
        sa.Column("browser", sa.String(100), nullable=True),
        sa.Column("os", sa.String(100), nullable=True),
        sa.Column("response_time_ms", sa.Integer(), nullable=True),
        sa.Column("api_endpoint", sa.String(255), nullable=True),
        sa.Column("status_code", sa.Integer(), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                 ondelete="CASCADE", name="analytics_user_id_fkey"),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.id"],
                                 ondelete="SET NULL", name="analytics_session_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="analytics_pkey"),
    )
    op.create_index("ix_analytics_user_event", "analytics", ["user_id", "event_type"])
    op.create_index("ix_analytics_created_at", "analytics", ["created_at"])
    op.create_index("ix_analytics_event_type", "analytics", ["event_type", "created_at"])

    # ── daily_stats ────────────────────────────────────────────────
    op.create_table(
        "daily_stats",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("date", sa.String(10), nullable=False),
        sa.Column("total_users", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("active_users", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("new_users", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_messages", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_voice_inputs", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_documents_uploaded", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_complaints_created", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_searches", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("avg_response_time_ms", sa.Float(), nullable=True),
        sa.Column("total_api_calls", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("error_count", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_tokens_used", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("avg_tokens_per_request", sa.Float(), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name="daily_stats_pkey"),
        sa.UniqueConstraint("date", name="daily_stats_date_key"),
    )
    # Model declares unique=True on index, which creates a unique constraint in Postgres.
    op.create_index("ix_daily_stats_date", "daily_stats", ["date"], unique=True)

    # ── llm_usage ──────────────────────────────────────────────────
    op.create_table(
        "llm_usage",
        sa.Column("id", sa.UUID(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=True),
        sa.Column("session_id", sa.UUID(), nullable=True),
        sa.Column("model", sa.String(100), nullable=False),
        sa.Column("prompt_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("completion_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("total_tokens", sa.Integer(), server_default=sa.text("0"), nullable=False),
        sa.Column("estimated_cost", sa.Float(), nullable=True),
        sa.Column("currency", sa.String(10), server_default=sa.text("'USD'"), nullable=False),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("status", sa.String(50), nullable=True),
        sa.Column("intent", sa.String(100), nullable=True),
        sa.Column("language", sa.String(10), nullable=True),
        sa.Column("created_at",
                   postgresql.TIMESTAMP(timezone=True),
                   server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"],
                                 ondelete="CASCADE", name="llm_usage_user_id_fkey"),
        sa.ForeignKeyConstraint(["session_id"], ["chat_sessions.id"],
                                 ondelete="SET NULL", name="llm_usage_session_id_fkey"),
        sa.PrimaryKeyConstraint("id", name="llm_usage_pkey"),
    )
    op.create_index("ix_llm_usage_user", "llm_usage", ["user_id", "created_at"])
    op.create_index("ix_llm_usage_model", "llm_usage", ["model", "created_at"])


# ─────────────────────────────────────────────────────────────────────
#  Downgrade
# ─────────────────────────────────────────────────────────────────────
def downgrade() -> None:
    # Drop tables in reverse dependency order
    op.drop_table("llm_usage")
    op.drop_table("daily_stats")
    op.drop_table("analytics")
    op.drop_table("bookmarks")
    op.drop_table("feedback")
    op.drop_table("complaint_templates")
    op.drop_table("complaints")
    op.drop_table("document_chunks")
    op.drop_table("documents")
    _drop_enums()