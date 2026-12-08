"""Feed rebuild enqueue + dispatch.

The RSS cache/CDN worker is owned by another work order (S6-POD-033).  This
module keeps a durable ``feed_rebuild_jobs`` row *and* actually hands the job
to one of three dispatch backends so a settings change is provably followed by
a rebuild attempt:

* ``inline``  - render ``feed.xml`` into ``PODCAST_FEED_STORAGE_DIR`` now;
* ``queued``  - publish a JSON payload to ``PODCAST_FEED_DISPATCH_URL`` when set,
  otherwise append it to ``PODCAST_FEED_DISPATCH_LOG_DIR`` (default
  ``app/logs/feed-rebuild-queue.log``); a queue worker tails that file;
* ``noop``    - record the job only (used by read-only demos).

``dispatch_feed_rebuild`` raises :class:`FeedDispatchError` when the backend
rejects the payload; the API rolls the settings change back and persists a
failed job in a separate transaction.
"""

from __future__ import annotations

import json
import logging
import os
import urllib.request
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from ..auth import Principal
from ..config import Settings
from ..models import FeedRebuildJob, PodcastColumn
from .feed import build_feed_xml

logger = logging.getLogger("podcast.feed.rebuild")

REBUILD_MODES = frozenset({"inline", "queued", "noop"})


class FeedDispatchError(RuntimeError):
    """The selected dispatch backend could not accept the rebuild job."""


@dataclass(frozen=True)
class DispatchResult:
    dispatched: bool
    mode: str
    target: str | None = None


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
        "owner_contact_configured": bool(column.feed_owner_contact)
        or settings.owner_contact_configured,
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


def _write_log_line(settings: Settings, record: dict[str, Any]) -> str:
    log_dir = Path(settings.feed_dispatch_log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)
    log_file = log_dir / "feed-rebuild-queue.log"
    with log_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(record, ensure_ascii=False, sort_keys=True) + "\n")
    return str(log_file)


def publish_feed_rebuild(payload: dict[str, Any], settings: Settings) -> str:
    """Hand a rebuild payload to the queue adapter.

    Default adapter appends one JSON line to the dispatch log (a worker tails
    it).  Setting ``PODCAST_FEED_DISPATCH_URL`` switches to an HTTP POST, and
    any non-2xx answer is a dispatch failure.
    """

    if settings.feed_dispatch_url:
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        request = urllib.request.Request(
            settings.feed_dispatch_url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(request, timeout=5) as response:
                status_code = getattr(response, "status", 0) or response.getcode()
                if status_code >= 300:
                    raise FeedDispatchError(
                        "queue endpoint returned HTTP " + str(status_code)
                    )
        except FeedDispatchError:
            raise
        except Exception as exc:  # network errors, timeouts, DNS
            raise FeedDispatchError("queue endpoint unreachable: " + str(exc)) from exc
        return settings.feed_dispatch_url

    return _write_log_line(settings, {"kind": "feed_rebuild", "payload": payload})


def dispatch_feed_rebuild(
    job: FeedRebuildJob,
    column: PodcastColumn,
    settings: Settings,
) -> DispatchResult:
    """Dispatch one enqueued job through the configured backend."""

    mode = (settings.feed_rebuild_mode or "queued").strip().lower()
    if mode not in REBUILD_MODES:
        raise FeedDispatchError("unknown FEED_REBUILD_MODE: " + mode)

    base_payload = dict(job.payload or {})
    payload = {
        **base_payload,
        "job_id": str(job.id),
        "reason": job.reason,
        "requested_by": job.requested_by,
        "dispatched_at": datetime.now(timezone.utc).isoformat(),
    }

    target: str | None = None
    if mode == "noop":
        job.status = "skipped"
        job.payload = {**base_payload, "dispatch": {"mode": mode, "dispatched": False}}
        logger.info("feed rebuild job %s recorded in noop mode", job.id)
        return DispatchResult(dispatched=False, mode=mode)

    if mode == "inline":
        xml = build_feed_xml(column, settings)
        target_path = (
            Path(settings.feed_storage_dir) / str(column.org_id) / column.code / "feed.xml"
        )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path = target_path.with_name("feed.xml.tmp")
        tmp_path.write_text(xml, encoding="utf-8")
        os.replace(tmp_path, target_path)
        target = str(target_path)
        _write_log_line(
            settings,
            {"kind": "feed_rebuild_inline", "job_id": str(job.id), "target": target},
        )
        logger.info("feed rebuild job %s rendered inline to %s", job.id, target)
    else:
        target = publish_feed_rebuild(payload, settings)
        logger.info("feed rebuild job %s published to %s", job.id, target)

    job.status = "dispatched"
    job.payload = {
        **base_payload,
        "dispatch": {"mode": mode, "dispatched": True, "target": target},
    }
    return DispatchResult(dispatched=True, mode=mode, target=target)