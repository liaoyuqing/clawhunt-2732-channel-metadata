"""Read/write operations for podcast column settings."""

from __future__ import annotations

import uuid
from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..apple_categories import DEFAULT_CATEGORY, DEFAULT_SUBCATEGORY
from ..auth import Principal
from ..config import Settings
from ..models import PodcastColumn, PodcastColumnAuditLog
from ..schemas import ColumnOut, ColumnPatch, FeedCategoryOut
from .feed import feed_url_for, image_url_for


def list_columns(session: Session, principal: Principal) -> list[PodcastColumn]:
    statement = (
        select(PodcastColumn)
        .where(
            PodcastColumn.org_id == principal.org_id,
            PodcastColumn.site_id == principal.site_id,
            PodcastColumn.deleted_at.is_(None),
        )
        .order_by(PodcastColumn.name)
    )
    return list(session.scalars(statement))


def get_column(
    session: Session, principal: Principal, code: str, *, include_deleted: bool = False
) -> PodcastColumn | None:
    statement = select(PodcastColumn).where(
        PodcastColumn.org_id == principal.org_id,
        PodcastColumn.site_id == principal.site_id,
        PodcastColumn.code == code,
    )
    if not include_deleted:
        statement = statement.where(PodcastColumn.deleted_at.is_(None))
    return session.scalars(statement).first()


def latest_audits_by_code(
    session: Session, principal: Principal
) -> dict[str, PodcastColumnAuditLog]:
    statement = (
        select(PodcastColumnAuditLog)
        .where(
            PodcastColumnAuditLog.org_id == principal.org_id,
            PodcastColumnAuditLog.site_id == principal.site_id,
        )
        .order_by(PodcastColumnAuditLog.created_at.desc())
    )
    latest: dict[str, PodcastColumnAuditLog] = {}
    for entry in session.scalars(statement):
        latest.setdefault(entry.column_code, entry)
    return latest


def serialize_column(
    column: PodcastColumn,
    settings: Settings,
    *,
    last_audit_id: uuid.UUID | None = None,
) -> ColumnOut:
    return ColumnOut(
        id=column.id,
        org_id=column.org_id,
        site_id=column.site_id,
        code=column.code,
        name=column.name,
        summary=column.summary,
        status=column.status,
        feed_title=column.feed_title,
        feed_description=column.feed_description,
        feed_author=column.feed_author,
        feed_owner_name=column.feed_owner_name,
        feed_owner_contact_configured=bool(column.feed_owner_contact),
        feed_category=FeedCategoryOut(
            primary=column.feed_category or DEFAULT_CATEGORY,
            subcategory=column.feed_subcategory,
        ),
        feed_explicit=bool(column.feed_explicit),
        feed_copyright=column.feed_copyright,
        feed_image_key=column.feed_image_key,
        feed_image_url=image_url_for(column, settings),
        default_distribution_channels=list(column.default_distribution_channels or []),
        feed_url=feed_url_for(column, settings),
        updated_at=column.updated_at or datetime.now(timezone.utc),
        updated_by=column.updated_by,
        last_audit_id=last_audit_id,
    )


def apply_patch(column: PodcastColumn, patch: ColumnPatch) -> tuple[dict[str, Any], dict[str, Any]]:
    values = patch.changed_columns()
    before: dict[str, Any] = {}
    after: dict[str, Any] = {}
    for field, value in values.items():
        before[field] = getattr(column, field, None)
        setattr(column, field, value)
        after[field] = value
    return before, after


def latest_audit_for(
    session: Session, principal: Principal, column_code: str
) -> PodcastColumnAuditLog | None:
    statement = (
        select(PodcastColumnAuditLog)
        .where(
            PodcastColumnAuditLog.org_id == principal.org_id,
            PodcastColumnAuditLog.site_id == principal.site_id,
            PodcastColumnAuditLog.column_code == column_code,
        )
        .order_by(PodcastColumnAuditLog.created_at.desc())
        .limit(1)
    )
    return session.scalars(statement).first()
