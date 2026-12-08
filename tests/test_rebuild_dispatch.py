"""Feed rebuild dispatch: modes, spy call-count, failure rollback."""

from __future__ import annotations

import uuid
from dataclasses import replace
from pathlib import Path

from sqlalchemy import select

from app import models
from app.routers import admin_columns
from app.services import rebuild as rebuild_service
from app.services.rebuild import DispatchResult, FeedDispatchError
from tests.conftest import ADMIN_HEADERS


def test_patch_dispatches_the_job_exactly_once(monkeypatch, client, session) -> None:
    calls: list[dict[str, object]] = []

    def spy(job, column, settings) -> DispatchResult:
        calls.append({"job_id": job.id, "code": column.code})
        return DispatchResult(dispatched=True, mode="queued", target="test-queue")

    monkeypatch.setattr(admin_columns, "dispatch_feed_rebuild", spy)
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "触发重建"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(calls) == 1
    assert calls[0]["job_id"] == uuid.UUID(body["feed_rebuild_job_id"])
    assert calls[0]["code"] == "founder-voice"
    assert body["feed_rebuild_mode"] == "queued"
    assert body["feed_rebuild_dispatched"] is True

    audit = session.scalars(select(models.PodcastColumnAuditLog)).one()
    meta = audit.changed_fields["_feed_rebuild"]
    assert meta["job_id"] == body["feed_rebuild_job_id"]
    assert meta["dispatched"] is True


def test_queued_mode_publishes_the_payload(monkeypatch, client) -> None:
    published: list[dict[str, object]] = []

    def fake_publish(payload, settings) -> str:
        published.append(payload)
        return "test-queue-log"

    monkeypatch.setattr(rebuild_service, "publish_feed_rebuild", fake_publish)
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "入队重建"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert len(published) == 1
    payload = published[0]
    assert payload["job_id"] == body["feed_rebuild_job_id"]
    assert payload["code"] == "founder-voice"
    assert payload["feed_title"] == "入队重建"


def test_inline_mode_writes_feed_xml(app, client, settings, session) -> None:
    app.state.settings = replace(settings, feed_rebuild_mode="inline")
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "内联重建标题"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["feed_rebuild_mode"] == "inline"
    assert body["feed_rebuild_dispatched"] is True
    target = Path(body["feed_rebuild_target"])
    assert target.is_file()
    assert "内联重建标题" in target.read_text(encoding="utf-8")

    job = session.scalars(select(models.FeedRebuildJob)).one()
    assert job.status == "dispatched"
    assert job.payload["dispatch"]["mode"] == "inline"


def test_noop_mode_records_without_dispatching(app, client, settings, session) -> None:
    app.state.settings = replace(settings, feed_rebuild_mode="noop")
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "仅记录"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["feed_rebuild_dispatched"] is False
    job = session.scalars(select(models.FeedRebuildJob)).one()
    assert job.status == "skipped"


def test_dispatch_failure_rolls_back_and_marks_job_failed(monkeypatch, client, session) -> None:
    def boom(job, column, settings):
        raise FeedDispatchError("queue is down")

    monkeypatch.setattr(admin_columns, "dispatch_feed_rebuild", boom)
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "应该回滚"},
    )
    assert response.status_code == 502, response.text
    detail = response.json()["detail"]
    assert detail["code"] == "feed_rebuild_failed"
    assert "queue is down" in detail["message"]

    session.expire_all()
    stored = session.scalars(
        select(models.PodcastColumn).where(models.PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_title == "创始人会客厅"
    assert session.scalars(select(models.PodcastColumnAuditLog)).all() == []
    jobs = session.scalars(select(models.FeedRebuildJob)).all()
    assert len(jobs) == 1
    assert jobs[0].status == "failed"
    assert "queue is down" in jobs[0].payload["dispatch"]["error"]
    assert jobs[0].id == uuid.UUID(detail["job_id"])