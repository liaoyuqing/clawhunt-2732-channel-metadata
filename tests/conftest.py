"""Test fixtures: an app wired to a throwaway database and fictional rows."""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.db import Base, make_engine, make_session_factory
from app.main import create_app
from app.models import PodcastColumn

ORG_ID = uuid.UUID("11111111-1111-4111-8111-111111111111")
SITE_ID = uuid.UUID("22222222-2222-4222-8222-222222222222")
OTHER_ORG_ID = uuid.UUID("33333333-3333-4333-8333-333333333333")

ADMIN_HEADERS = {
    "X-Operator-Id": "op-admin-001",
    "X-Operator-Roles": "podcast_admin",
    "X-Org-Id": str(ORG_ID),
    "X-Site-Id": str(SITE_ID),
    "X-IAM-Stub-Token": "test-stub-token",
}
EDITOR_HEADERS = {
    "X-Operator-Id": "op-editor-002",
    "X-Operator-Roles": "podcast_editor",
    "X-Org-Id": str(ORG_ID),
    "X-Site-Id": str(SITE_ID),
    "X-IAM-Stub-Token": "test-stub-token",
}
VIEWER_HEADERS = {
    "X-Operator-Id": "op-viewer-003",
    "X-Operator-Roles": "podcast_viewer",
    "X-Org-Id": str(ORG_ID),
    "X-Site-Id": str(SITE_ID),
    "X-IAM-Stub-Token": "test-stub-token",
}
OTHER_ORG_HEADERS = {
    "X-Operator-Id": "op-admin-900",
    "X-Operator-Roles": "podcast_admin",
    "X-Org-Id": str(OTHER_ORG_ID),
    "X-Site-Id": str(SITE_ID),
    "X-IAM-Stub-Token": "test-stub-token",
}


STUB_TOKEN = "test-stub-token"


def build_settings(
    tmp_path: Path,
    *,
    owner_contact: str | None = "owner@example.com",
    **overrides,
) -> Settings:
    database_url = os.environ.get("TEST_DATABASE_URL") or (
        "sqlite:///" + str(tmp_path / "test.db")
    )
    values = dict(
        database_url=database_url,
        feed_owner_name="示例内容中心",
        feed_owner_contact=owner_contact or "",
        feed_owner_email="owner@example.com" if owner_contact else "",
        feed_public_base_url="https://feeds.example.com",
        media_root=str(tmp_path / "media"),
        feed_rebuild_mode="queued",
        feed_storage_dir=str(tmp_path / "feeds"),
        feed_dispatch_log_dir=str(tmp_path / "logs"),
        iam_mode="stub",
        iam_stub_token=STUB_TOKEN,
    )
    values.update(overrides)
    return Settings(**values)


def seed_columns(session, contact: str | None = None) -> None:
    session.add_all(
        [
            PodcastColumn(
                org_id=ORG_ID,
                site_id=SITE_ID,
                code="founder-voice",
                name="创始人会客厅",
                summary="访谈栏目",
                status="published",
                feed_title="创始人会客厅",
                feed_description="记录真实的经营判断。",
                feed_author="内容中心",
                feed_owner_name="内容中心",
                feed_category="Business",
                feed_subcategory="Entrepreneurship",
                feed_explicit=False,
                feed_copyright="示例内容，仅用于演示",
                default_distribution_channels=["apple_podcasts"],
                feed_owner_contact=contact,
                created_by="seed",
            ),
            PodcastColumn(
                org_id=ORG_ID,
                site_id=SITE_ID,
                code="industry-radar",
                name="产业雷达",
                summary="产业观察",
                status="draft",
                feed_title="产业雷达",
                feed_category="Business",
                feed_subcategory="Investing",
                default_distribution_channels=["apple_podcasts", "spotify"],
                feed_owner_contact=contact,
                created_by="seed",
            ),
            PodcastColumn(
                org_id=OTHER_ORG_ID,
                site_id=SITE_ID,
                code="other-org-column",
                name="外部组织栏目",
                status="published",
                feed_title="外部组织栏目",
                default_distribution_channels=["apple_podcasts"],
                created_by="seed",
            ),
        ]
    )
    session.commit()


@pytest.fixture()
def settings(tmp_path: Path) -> Settings:
    return build_settings(tmp_path)


@pytest.fixture()
def app(settings: Settings):
    application = create_app(settings)
    # Start from a clean schema so a shared PostgreSQL database can be reused
    # even after an interrupted run.
    Base.metadata.drop_all(application.state.engine)
    Base.metadata.create_all(application.state.engine)
    factory = make_session_factory(application.state.engine)
    with factory() as session:
        seed_columns(session, settings.feed_owner_contact or None)
    yield application
    Base.metadata.drop_all(application.state.engine)
    application.state.engine.dispose()


@pytest.fixture()
def client(app) -> Iterator[TestClient]:
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def session(app):
    factory = make_session_factory(app.state.engine)
    with factory() as db_session:
        yield db_session
