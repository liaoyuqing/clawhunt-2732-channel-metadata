"""Feed rebuild dispatch stub.

The RSS cache/CDN worker is owned by another work order.  This module only
records a durable rebuild request inside the same transaction as the settings
change, so the worker can pick it up (SELECT ... WHERE status = 'queued').
Swapping the stub for a real queue means replacing the body of
enqueue_feed_rebuild.
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from ..auth import Principal
from ..config import Settings
from ..models import FeedRebuildJob, PodcastColumn


def feed_snapshot(column: PodcastColumn, settings: Settings) -> dict[str, Any]:
    """Metadata the worker needs to regenerate the XML, without secrets."""

    return {
        "code": column.code,
        "org_id": str(column.org_id),
        "site_id": str(column.site_id),
        "feed_title": column.feed_title or column.name,
        "feed_description": column.feed_description or column.summary or "",
        "feed_author": column.feed_author,
        "feed_owner_name": column.feed_owner_name or settings.feed_owner_name,
        "owner_contact_configured": settings.owner_contact_configured,
        "feed_category": column.feed_category,
        "feed_subcategory": column.feed_subcategory,
        "feed_explicit": column.feed_explicit,
        "feed_copyright": column.feed_copyright,
        "feed_image_key": column.feed_image_key,
        "default_distribution_channels": list(column.default_distribution_channels or []),
    }


def enqueue_feed_rebuild(
    session: Session,
    *,
    principal: Principal | None,
    column: PodcastColumn,
    settings: Settings,
    reason: str,
) -> FeedRebuildJob:
    job = FeedRebuildJob(
        org_id=column.org_id,
        site_id=column.site_id,
        column_code=column.code,
        reason=reason,
        status="queued",
        requested_by=principal.operator_id if principal else None,
        payload=feed_snapshot(column, settings),
    )
    session.add(job)
    session.flush()
    return job
