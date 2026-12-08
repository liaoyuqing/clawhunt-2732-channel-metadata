"""Public RSS endpoint rendered from the stored channel metadata."""

from __future__ import annotations

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import Settings
from ..deps import get_session, get_settings_from_app
from ..models import PodcastColumn
from ..services.feed import build_feed_xml

router = APIRouter(prefix="/api/podcast", tags=["podcast-feed"])

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings_from_app)]


@router.get("/orgs/{org_id}/columns/{code}/feed.xml")
def get_feed(
    org_id: uuid.UUID,
    code: str,
    session: SessionDep,
    settings: SettingsDep,
) -> Response:
    column = session.scalars(
        select(PodcastColumn).where(
            PodcastColumn.org_id == org_id,
            PodcastColumn.code == code,
            PodcastColumn.deleted_at.is_(None),
        )
    ).first()
    if column is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="feed not found")
    xml = build_feed_xml(column, settings)
    return Response(content=xml, media_type="application/rss+xml; charset=utf-8")
