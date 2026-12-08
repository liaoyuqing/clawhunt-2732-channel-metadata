"""Audit trail and feed rebuild queue.

Revision ID: 0003_audit_rebuild
Revises: 0002_feed_metadata
"""

from __future__ import annotations

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0003_audit_rebuild"
down_revision: Union[str, None] = "0002_feed_metadata"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "podcast_column_audit_logs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("column_code", sa.String(length=64), nullable=False),
        sa.Column("actor_id", sa.String(length=64), nullable=False),
        sa.Column("actor_roles", sa.String(length=256), nullable=False),
        sa.Column("action", sa.String(length=32), nullable=False),
        sa.Column("changed_fields", sa.JSON(), nullable=False),
        sa.Column("request_id", sa.String(length=64), nullable=True),
        sa.Column("feed_rebuild_job_id", sa.Uuid(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("created_by", sa.String(length=64), nullable=True),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_podcast_column_audit_logs_org_id", "podcast_column_audit_logs", ["org_id"])
    op.create_index("ix_podcast_column_audit_logs_site_id", "podcast_column_audit_logs", ["site_id"])
    op.create_index(
        "ix_podcast_column_audit_logs_column_code",
        "podcast_column_audit_logs",
        ["column_code"],
    )

    op.create_table(
        "feed_rebuild_jobs",
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("org_id", sa.Uuid(), nullable=False),
        sa.Column("site_id", sa.Uuid(), nullable=False),
        sa.Column("column_code", sa.String(length=64), nullable=False),
        sa.Column("reason", sa.String(length=64), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("requested_by", sa.String(length=64), nullable=True),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_feed_rebuild_jobs_org_id", "feed_rebuild_jobs", ["org_id"])
    op.create_index("ix_feed_rebuild_jobs_site_id", "feed_rebuild_jobs", ["site_id"])
    op.create_index("ix_feed_rebuild_jobs_column_code", "feed_rebuild_jobs", ["column_code"])


def downgrade() -> None:
    op.drop_index("ix_feed_rebuild_jobs_column_code", table_name="feed_rebuild_jobs")
    op.drop_index("ix_feed_rebuild_jobs_site_id", table_name="feed_rebuild_jobs")
    op.drop_index("ix_feed_rebuild_jobs_org_id", table_name="feed_rebuild_jobs")
    op.drop_table("feed_rebuild_jobs")
    op.drop_index("ix_podcast_column_audit_logs_column_code", table_name="podcast_column_audit_logs")
    op.drop_index("ix_podcast_column_audit_logs_site_id", table_name="podcast_column_audit_logs")
    op.drop_index("ix_podcast_column_audit_logs_org_id", table_name="podcast_column_audit_logs")
    op.drop_table("podcast_column_audit_logs")
