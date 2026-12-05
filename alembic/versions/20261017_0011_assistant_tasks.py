"""Persist assistant tasks and their agent execution summaries."""

from __future__ import annotations

import sqlalchemy as sa
from alembic import op

revision = "20261017_0011"
down_revision = "20261016_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # ChatSession/ChatMessage have been ORM models since before this revision,
    # and development databases received them through create_all().  The
    # migration chain never created them, however, so a clean PostgreSQL
    # install could not create assistant_tasks' session foreign key.  Create
    # the missing tables conditionally to support both clean installs and
    # databases where create_all() already materialized them.
    inspector = sa.inspect(op.get_bind())
    existing_tables = set(inspector.get_table_names())

    if "chat_sessions" not in existing_tables:
        op.create_table(
            "chat_sessions",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
            sa.Column("title", sa.String(length=200), nullable=False),
            sa.Column("subject", sa.String(length=50), nullable=False, server_default=""),
            sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()),
            sa.Column(
                "last_message_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
        )
        existing_tables.add("chat_sessions")

    if "chat_messages" not in existing_tables:
        op.create_table(
            "chat_messages",
            sa.Column("id", sa.Integer(), primary_key=True),
            sa.Column("session_id", sa.Integer(), sa.ForeignKey("chat_sessions.id"), nullable=False),
            sa.Column("role", sa.String(length=20), nullable=False),
            sa.Column("content", sa.Text(), nullable=False),
            sa.Column("model_used", sa.String(length=50), nullable=False, server_default=""),
            sa.Column("metadata_json", sa.JSON(), nullable=False, server_default=sa.text("'{}'")),
            sa.Column(
                "created_at",
                sa.DateTime(),
                nullable=False,
                server_default=sa.text("CURRENT_TIMESTAMP"),
            ),
        )

    # Index=True on ORM fields created these names in create_all() databases.
    # Add only missing indexes when repairing a migration-managed database.
    inspector = sa.inspect(op.get_bind())
    indexes = {name: {item["name"] for item in inspector.get_indexes(name)} for name in (
        "chat_sessions", "chat_messages"
    )}
    if "ix_chat_sessions_user_id" not in indexes["chat_sessions"]:
        op.create_index("ix_chat_sessions_user_id", "chat_sessions", ["user_id"])
    if "ix_chat_messages_session_id" not in indexes["chat_messages"]:
        op.create_index("ix_chat_messages_session_id", "chat_messages", ["session_id"])

    op.create_table(
        "assistant_tasks",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("session_id", sa.Integer(), sa.ForeignKey("chat_sessions.id"), nullable=False),
        sa.Column("client_request_id", sa.String(80), nullable=False),
        sa.Column("task_type", sa.String(30), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("current_step", sa.String(100), nullable=False),
        sa.Column("request_json", sa.JSON(), nullable=False),
        sa.Column("result_json", sa.JSON(), nullable=False),
        sa.Column("error_code", sa.String(80), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("updated_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
        sa.UniqueConstraint("user_id", "client_request_id", name="uq_assistant_task_request"),
    )
    op.create_index("ix_assistant_tasks_user_id", "assistant_tasks", ["user_id"])
    op.create_index("ix_assistant_tasks_session_id", "assistant_tasks", ["session_id"])
    op.create_index("ix_assistant_tasks_status", "assistant_tasks", ["status"])
    op.create_table(
        "assistant_agent_executions",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("task_id", sa.Integer(), sa.ForeignKey("assistant_tasks.id"), nullable=False),
        sa.Column("agent_code", sa.String(80), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("elapsed_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_code", sa.String(80), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(), nullable=False, server_default=sa.text("CURRENT_TIMESTAMP")),
        sa.Column("completed_at", sa.DateTime(), nullable=True),
    )
    op.create_index("ix_assistant_agent_executions_task_id", "assistant_agent_executions", ["task_id"])


def downgrade() -> None:
    op.drop_index("ix_assistant_agent_executions_task_id", table_name="assistant_agent_executions")
    op.drop_table("assistant_agent_executions")
    op.drop_index("ix_assistant_tasks_status", table_name="assistant_tasks")
    op.drop_index("ix_assistant_tasks_session_id", table_name="assistant_tasks")
    op.drop_index("ix_assistant_tasks_user_id", table_name="assistant_tasks")
    op.drop_table("assistant_tasks")
