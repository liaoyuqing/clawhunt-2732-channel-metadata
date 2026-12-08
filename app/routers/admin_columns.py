"""Admin API for podcast column feed metadata."""

from __future__ import annotations

import uuid
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..apple_categories import (
    DEFAULT_CATEGORY,
    DEFAULT_SUBCATEGORY,
    category_table_payload,
)
from ..auth import Principal, get_principal, request_id_of, require_podcast_admin
from ..config import Settings
from ..deps import get_session, get_settings_from_app
from ..models import FeedRebuildJob, PodcastColumn
from ..schemas import (
    AuditLogListOut,
    AuditLogOut,
    CategoryTableOut,
    ColumnListOut,
    ColumnOut,
    ColumnPatch,
    ColumnUpdateOut,
)
from ..services.audit import record_column_change
from ..services.columns import (
    apply_patch,
    get_column,
    latest_audit_for,
    latest_audits_by_code,
    list_columns,
    serialize_column,
)
from ..services.cover import CoverValidationError, validate_cover
from ..services.rebuild import (
    FeedDispatchError,
    dispatch_feed_rebuild,
    enqueue_feed_rebuild,
    feed_snapshot,
)

router = APIRouter(prefix="/api/admin/podcast", tags=["podcast-admin"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings_from_app)]
PrincipalDep = Annotated[Principal, Depends(get_principal)]
AdminDep = Annotated[Principal, Depends(require_podcast_admin)]


def _record_failed_job(
    request: Request,
    *,
    settings: Settings,
    org_id: uuid.UUID,
    site_id: uuid.UUID,
    column_code: str,
    reason: str,
    requested_by: str | None,
    payload: dict[str, object],
    error: str,
) -> uuid.UUID:
    """Persist a failed dispatch in its own transaction after the rollback."""

    factory = request.app.state.session_factory
    with factory() as session:
        job = FeedRebuildJob(
            org_id=org_id,
            site_id=site_id,
            column_code=column_code,
            reason=reason,
            status="failed",
            requested_by=requested_by,
            payload={**payload, "dispatch": {"dispatched": False, "error": error}},
        )
        session.add(job)
        session.commit()
        session.refresh(job)
        return job.id


def _dispatch_or_502(
    request: Request,
    *,
    session: Session,
    settings: Settings,
    job: FeedRebuildJob,
    column: PodcastColumn,
    principal: Principal,
    reason: str,
    payload: dict[str, object],
) -> tuple[object, dict[str, object]]:
    """Dispatch the job; on failure roll back and persist a failed job row."""

    org_id, site_id, column_code = job.org_id, job.site_id, job.column_code
    try:
        result = dispatch_feed_rebuild(job, column, settings)
    except FeedDispatchError as exc:
        session.rollback()
        failed_id = _record_failed_job(
            request,
            settings=settings,
            org_id=org_id,
            site_id=site_id,
            column_code=column_code,
            reason=reason,
            requested_by=principal.operator_id,
            payload=payload,
            error=str(exc),
        )
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail={
                "code": "feed_rebuild_failed",
                "job_id": str(failed_id),
                "message": str(exc),
            },
        ) from exc
    return result, {
        "job_id": str(job.id),
        "mode": result.mode,  # type: ignore[attr-defined]
        "dispatched": result.dispatched,  # type: ignore[attr-defined]
        "target": result.target,  # type: ignore[attr-defined]
    }


@router.get("/columns", response_model=ColumnListOut)
def get_columns(
    principal: PrincipalDep,
    session: SessionDep,
    settings: SettingsDep,
) -> ColumnListOut:
    columns = list_columns(session, principal)
    latest = latest_audits_by_code(session, principal)
    items: list[ColumnOut] = []
    for column in columns:
        audit = latest.get(column.code)
        items.append(
            serialize_column(
                column,
                settings,
                last_audit_id=audit.id if audit else None,
            )
        )
    return ColumnListOut(items=items, total=len(items))


@router.get("/categories", response_model=CategoryTableOut)
def get_categories(principal: PrincipalDep) -> CategoryTableOut:
    return CategoryTableOut(
        categories=category_table_payload(),
        default_primary=DEFAULT_CATEGORY,
        default_subcategory=DEFAULT_SUBCATEGORY,
    )


@router.get("/columns/{code}/audit", response_model=AuditLogListOut)
def get_column_audit(
    code: str,
    principal: PrincipalDep,
    session: SessionDep,
    limit: int = 20,
) -> AuditLogListOut:
    if get_column(session, principal, code) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="column not found")
    from ..models import PodcastColumnAuditLog

    statement = (
        select(PodcastColumnAuditLog)
        .where(
            PodcastColumnAuditLog.org_id == principal.org_id,
            PodcastColumnAuditLog.site_id == principal.site_id,
            PodcastColumnAuditLog.column_code == code,
        )
        .order_by(PodcastColumnAuditLog.created_at.desc())
        .limit(max(1, min(limit, 100)))
    )
    entries = [AuditLogOut.model_validate(item) for item in session.scalars(statement)]
    return AuditLogListOut(items=entries, total=len(entries))


@router.patch("/columns/{code}", response_model=ColumnUpdateOut)
def update_column(
    code: str,
    payload: ColumnPatch,
    principal: AdminDep,
    session: SessionDep,
    settings: SettingsDep,
    request: Request,
    request_id: Annotated[str | None, Depends(request_id_of)] = None,
) -> ColumnUpdateOut:
    column = get_column(session, principal, code)
    if column is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="column not found")
    if not payload.model_fields_set:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="at least one field must be provided",
        )
    before, after = apply_patch(column, payload)
    column.updated_by = principal.operator_id
    session.flush()
    job = enqueue_feed_rebuild(
        session,
        principal=principal,
        column=column,
        settings=settings,
        reason="column_settings_updated",
    )
    audit = record_column_change(
        session,
        principal=principal,
        column_code=column.code,
        action="update",
        before=before,
        after=after,
        request_id=request_id,
        rebuild_job_id=job.id,
    )
    snapshot = dict(job.payload or {})
    result, dispatch_meta = _dispatch_or_502(
        request,
        session=session,
        settings=settings,
        job=job,
        column=column,
        principal=principal,
        reason="column_settings_updated",
        payload=snapshot,
    )
    audit.changed_fields = {**audit.changed_fields, "_feed_rebuild": dispatch_meta}
    session.commit()
    session.refresh(column)
    out = serialize_column(column, settings, last_audit_id=audit.id)
    return ColumnUpdateOut(
        **out.model_dump(),
        audit_id=audit.id,
        feed_rebuild_job_id=job.id,
        feed_rebuild_mode=result.mode,  # type: ignore[attr-defined]
        feed_rebuild_dispatched=result.dispatched,  # type: ignore[attr-defined]
        feed_rebuild_target=result.target,  # type: ignore[attr-defined]
    )


def _safe_filename(filename: str | None) -> None:
    if filename and (".." in filename or "/" in filename or "\\" in filename):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_filename", "message": "cover filename is not allowed"},
        )


@router.post("/columns/{code}/cover", response_model=ColumnUpdateOut)
async def upload_cover(
    code: str,
    request: Request,
    principal: AdminDep,
    session: SessionDep,
    settings: SettingsDep,
    request_id: Annotated[str | None, Depends(request_id_of)] = None,
    file: Annotated[UploadFile, File()] = ...,
) -> ColumnUpdateOut:
    column = get_column(session, principal, code)
    if column is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="column not found")
    _safe_filename(file.filename)
    data = await file.read(settings.max_cover_bytes + 1)
    try:
        cover = validate_cover(data, file.content_type, settings.max_cover_bytes)
    except CoverValidationError as exc:
        raise HTTPException(
            status_code=exc.http_status,
            detail={"code": exc.code, "message": exc.message},
        ) from exc

    relative_key = (
        str(principal.org_id)
        + "/"
        + code
        + "/"
        + uuid.uuid4().hex
        + cover.extension
    )
    root = Path(settings.media_root).resolve()
    target = (root / relative_key).resolve()
    if ".." in Path(relative_key).parts or (target != root and root not in target.parents):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail={"code": "invalid_storage_path", "message": "cover path escapes the media root"},
        )
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(data)

    before = {"feed_image_key": column.feed_image_key}
    column.feed_image_key = relative_key
    column.updated_by = principal.operator_id
    session.flush()
    job = enqueue_feed_rebuild(
        session,
        principal=principal,
        column=column,
        settings=settings,
        reason="cover_updated",
    )
    audit = record_column_change(
        session,
        principal=principal,
        column_code=code,
        action="cover_upload",
        before=before,
        after={"feed_image_key": relative_key},
        request_id=request_id,
        rebuild_job_id=job.id,
    )
    snapshot = dict(job.payload or {})
    try:
        result, dispatch_meta = _dispatch_or_502(
            request,
            session=session,
            settings=settings,
            job=job,
            column=column,
            principal=principal,
            reason="cover_updated",
            payload=snapshot,
        )
    except HTTPException:
        target.unlink(missing_ok=True)
        raise
    audit.changed_fields = {**audit.changed_fields, "_feed_rebuild": dispatch_meta}
    session.commit()
    session.refresh(column)
    out = serialize_column(column, settings, last_audit_id=audit.id)
    return ColumnUpdateOut(
        **out.model_dump(),
        audit_id=audit.id,
        feed_rebuild_job_id=job.id,
        feed_rebuild_mode=result.mode,  # type: ignore[attr-defined]
        feed_rebuild_dispatched=result.dispatched,  # type: ignore[attr-defined]
        feed_rebuild_target=result.target,  # type: ignore[attr-defined]
    )