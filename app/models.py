"""SQLAlchemy 2 models for podcast columns, audit trail and rebuild jobs."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    String,
    Text,
    UniqueConstraint,
    Uuid,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column

from .db import Base


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_by: Mapped[str | None] = mapped_column(String(64))
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PodcastColumn(TimestampMixin, Base):
    """A podcast column (channel) and its Apple Podcasts feed metadata."""

    __tablename__ = "podcast_columns"
    __table_args__ = (
        UniqueConstraint("org_id", "site_id", "code", name="uq_podcast_columns_scope_code"),
        CheckConstraint(
            "feed_description IS NULL OR length(feed_description) <= 4000",
            name="ck_podcast_columns_feed_description_len",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    code: Mapped[str] = mapped_column(String(64), nullable=False)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    summary: Mapped[str | None] = mapped_column(String(512))
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="draft")
    updated_by: Mapped[str | None] = mapped_column(String(64))

    # --- feed / channel metadata (added by migration 0002) -----------------
    feed_title: Mapped[str | None] = mapped_column(String(255))
    feed_description: Mapped[str | None] = mapped_column(Text)
    feed_author: Mapped[str | None] = mapped_column(String(255))
    feed_owner_name: Mapped[str | None] = mapped_column(String(255))
    feed_owner_contact: Mapped[str | None] = mapped_column(String(255))
    feed_category: Mapped[str] = mapped_column(String(64), nullable=False, default="Business")
    feed_subcategory: Mapped[str | None] = mapped_column(
        String(64), default="Entrepreneurship"
    )
    feed_explicit: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    feed_copyright: Mapped[str | None] = mapped_column(String(255))
    feed_image_key: Mapped[str | None] = mapped_column(String(512))
    default_distribution_channels: Mapped[list[str]] = mapped_column(
        JSON, nullable=False, default=lambda: ["apple_podcasts"]
    )


class PodcastColumnAuditLog(Base):
    """Append-only audit trail for settings changes."""

    __tablename__ = "podcast_column_audit_logs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    column_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    actor_id: Mapped[str] = mapped_column(String(64), nullable=False)
    actor_roles: Mapped[str] = mapped_column(String(256), nullable=False, default="")
    action: Mapped[str] = mapped_column(String(32), nullable=False)
    changed_fields: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    request_id: Mapped[str | None] = mapped_column(String(64))
    feed_rebuild_job_id: Mapped[uuid.UUID | None] = mapped_column(Uuid)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
    created_by: Mapped[str | None] = mapped_column(String(64))


class FeedRebuildJob(Base):
    """Rebuild queue stub.  A worker in another work order drains this table."""

    __tablename__ = "feed_rebuild_jobs"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    org_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    site_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False, index=True)
    column_code: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    reason: Mapped[str] = mapped_column(String(64), nullable=False)
    status: Mapped[str] = mapped_column(String(16), nullable=False, default="queued")
    requested_by: Mapped[str | None] = mapped_column(String(64))
    payload: Mapped[dict[str, object]] = mapped_column(JSON, nullable=False, default=dict)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )
