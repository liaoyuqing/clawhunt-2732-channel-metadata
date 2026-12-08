"""Append-only audit trail for column settings changes."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from ..auth import Principal
from ..models import PodcastColumnAuditLog


def _redact(field: str, value: Any) -> Any:
    if field == "feed_owner_contact":
        return "已设置" if value else "已清空"
    if isinstance(value, uuid.UUID):
        return str(value)
    if isinstance(value, (list, tuple)):
        return list(value)
    return value


def record_column_change(
    session: Session,
    *,
    principal: Principal,
    column_code: str,
    action: str,
    before: dict[str, Any],
    after: dict[str, Any],
    request_id: str | None,
    rebuild_job_id: uuid.UUID | None,
) -> PodcastColumnAuditLog:
    changed: dict[str, dict[str, Any]] = {}
    for field, new_value in after.items():
        old_value = before.get(field)
        if old_value == new_value:
            continue
        changed[field] = {
            "from": _redact(field, old_value),
            "to": _redact(field, new_value),
        }
    entry = PodcastColumnAuditLog(
        org_id=principal.org_id,
        site_id=principal.site_id,
        column_code=column_code,
        actor_id=principal.operator_id,
        actor_roles=",".join(sorted(principal.roles)),
        action=action,
        changed_fields=changed,
        request_id=request_id,
        feed_rebuild_job_id=rebuild_job_id,
        created_by=principal.operator_id,
    )
    session.add(entry)
    session.flush()
    return entry
