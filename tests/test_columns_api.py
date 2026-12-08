"""API behaviour for GET and PATCH /api/admin/podcast/columns."""

from __future__ import annotations

import uuid

from sqlalchemy import select

from app.models import FeedRebuildJob, PodcastColumn, PodcastColumnAuditLog
from tests.conftest import (
    ADMIN_HEADERS,
    EDITOR_HEADERS,
    ORG_ID,
    SITE_ID,
    VIEWER_HEADERS,
)


def test_list_returns_only_current_scope(client) -> None:
    response = client.get("/api/admin/podcast/columns", headers=VIEWER_HEADERS)
    assert response.status_code == 200
    payload = response.json()
    assert payload["total"] == 2
    codes = sorted(item["code"] for item in payload["items"])
    assert codes == ["founder-voice", "industry-radar"]
    first = payload["items"][0]
    assert set(
        [
            "feed_title",
            "feed_description",
            "feed_author",
            "feed_owner_name",
            "feed_owner_contact_configured",
            "feed_category",
            "feed_explicit",
            "feed_copyright",
            "feed_image_key",
            "default_distribution_channels",
            "feed_url",
        ]
    ).issubset(first.keys())


def test_owner_contact_is_masked_and_never_returned(client) -> None:
    response = client.get("/api/admin/podcast/columns", headers=ADMIN_HEADERS)
    body = response.text
    assert "owner@example.com" not in body
    configured = [item["feed_owner_contact_configured"] for item in response.json()["items"]]
    assert configured == [True, True]


def test_patch_updates_metadata_and_writes_audit(client, session) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers={**ADMIN_HEADERS, "X-Request-Id": "req-0001"},
        json={
            "feed_title": "创始人会客厅 第二季",
            "feed_description": "第二季聚焦产业协同。",
            "feed_author": "内容中心",
            "feed_owner_name": "内容中心",
            "feed_category": {"primary": "Business", "subcategory": "Management"},
            "feed_explicit": True,
            "feed_copyright": "示例内容，仅用于演示",
            "default_distribution_channels": ["apple_podcasts", "rss_self_hosted"],
        },
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["feed_title"] == "创始人会客厅 第二季"
    assert body["feed_category"] == {"primary": "Business", "subcategory": "Management"}
    assert body["feed_explicit"] is True
    assert body["default_distribution_channels"] == ["apple_podcasts", "rss_self_hosted"]
    assert body["audit_id"]
    assert body["feed_rebuild_job_id"]
    assert body["feed_rebuild_mode"] == "queued"
    assert body["feed_rebuild_dispatched"] is True

    stored = session.scalars(
        select(PodcastColumn).where(PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_title == "创始人会客厅 第二季"
    assert stored.updated_by == ADMIN_HEADERS["X-Operator-Id"]

    audit = session.scalars(select(PodcastColumnAuditLog)).one()
    assert audit.actor_id == ADMIN_HEADERS["X-Operator-Id"]
    assert audit.action == "update"
    assert audit.request_id == "req-0001"
    assert audit.changed_fields["feed_title"]["from"] == "创始人会客厅"
    assert audit.changed_fields["feed_title"]["to"] == "创始人会客厅 第二季"
    assert audit.changed_fields["feed_subcategory"]["to"] == "Management"
    assert audit.feed_rebuild_job_id == uuid.UUID(body["feed_rebuild_job_id"])

    job = session.scalars(select(FeedRebuildJob)).one()
    assert job.status == "dispatched"
    assert job.payload["dispatch"]["dispatched"] is True
    assert job.reason == "column_settings_updated"
    assert job.payload["feed_title"] == "创始人会客厅 第二季"
    assert job.payload["feed_category"] == "Business"


def test_patch_requires_podcast_admin(client, session) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=EDITOR_HEADERS,
        json={"feed_title": "越权修改"},
    )
    assert response.status_code == 403
    assert response.json()["detail"] == "podcast_admin role is required"
    stored = session.scalars(
        select(PodcastColumn).where(PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_title == "创始人会客厅"
    assert session.scalars(select(PodcastColumnAuditLog)).all() == []


def test_patch_requires_identity(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice", json={"feed_title": "匿名修改"}
    )
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "iam_not_configured"


def test_patch_unknown_code_returns_404(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/does-not-exist",
        headers=ADMIN_HEADERS,
        json={"feed_title": "不存在"},
    )
    assert response.status_code == 404


def test_patch_is_scoped_to_organisation(client, session) -> None:
    other_headers = {
        **ADMIN_HEADERS,
        "X-Org-Id": "33333333-3333-4333-8333-333333333333",
    }
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=other_headers,
        json={"feed_title": "跨组织修改"},
    )
    assert response.status_code == 404
    stored = session.scalars(
        select(PodcastColumn).where(PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_title == "创始人会客厅"


def test_patch_writes_owner_contact_without_echoing_it(client, session) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_owner_contact": "new-owner@example.com"},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert "feed_owner_contact" not in body
    assert body["feed_owner_contact_configured"] is True
    assert "new-owner@example.com" not in response.text

    stored = session.scalars(
        select(PodcastColumn).where(PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_owner_contact == "new-owner@example.com"

    # A later PATCH that omits the field must keep the stored value.
    kept = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "创始人会客厅 第三季"},
    )
    assert kept.status_code == 200, kept.text
    session.expire_all()
    stored = session.scalars(
        select(PodcastColumn).where(PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_owner_contact == "new-owner@example.com"


def test_patch_clears_owner_contact(client, session) -> None:
    cleared = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_owner_contact": None},
    )
    assert cleared.status_code == 200, cleared.text
    assert cleared.json()["feed_owner_contact_configured"] is False
    stored = session.scalars(
        select(PodcastColumn).where(PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_owner_contact is None


def test_owner_contact_audit_is_masked(client) -> None:
    client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_owner_contact": "masked@example.com"},
    )
    audit = client.get(
        "/api/admin/podcast/columns/founder-voice/audit", headers=ADMIN_HEADERS
    )
    assert audit.status_code == 200
    assert "masked@example.com" not in audit.text
    change = audit.json()["items"][0]["changed_fields"]["feed_owner_contact"]
    assert change["to"] == "已设置"
    assert change["from"] in {"已设置", "已清空"}


def test_patch_rejects_overlong_owner_contact(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_owner_contact": "a" * 256},
    )
    assert response.status_code == 422


def test_patch_rejects_description_over_4000(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/industry-radar",
        headers=ADMIN_HEADERS,
        json={"feed_description": "a" * 4001},
    )
    assert response.status_code == 422

    accepted = client.patch(
        "/api/admin/podcast/columns/industry-radar",
        headers=ADMIN_HEADERS,
        json={"feed_description": "b" * 4000},
    )
    assert accepted.status_code == 200, accepted.text
    assert len(accepted.json()["feed_description"]) == 4000


def test_patch_rejects_unknown_apple_category(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_category": {"primary": "Business", "subcategory": "NotARealSubcategory"}},
    )
    assert response.status_code == 422

    wrong_parent = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_category": {"primary": "NotARealCategory", "subcategory": "Entrepreneurship"}},
    )
    assert wrong_parent.status_code == 422


def test_patch_rejects_unknown_distribution_channel(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"default_distribution_channels": ["apple_podcasts", "unknown_channel"]},
    )
    assert response.status_code == 422

    empty = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"default_distribution_channels": []},
    )
    assert empty.status_code == 422


def test_patch_rejects_empty_body(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice", headers=ADMIN_HEADERS, json={}
    )
    assert response.status_code == 422


def test_categories_endpoint_returns_apple_table(client) -> None:
    response = client.get("/api/admin/podcast/categories", headers=VIEWER_HEADERS)
    assert response.status_code == 200
    body = response.json()
    assert body["default_primary"] == "Business"
    assert body["default_subcategory"] == "Entrepreneurship"
    by_name = {item["primary"]: item["subcategories"] for item in body["categories"]}
    assert "Business" in by_name
    assert "Entrepreneurship" in by_name["Business"]
    assert len(by_name) >= 18


def test_audit_endpoint_lists_changes(client) -> None:
    patched = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "创始人会客厅 第三季"},
    )
    assert patched.status_code == 200
    response = client.get(
        "/api/admin/podcast/columns/founder-voice/audit", headers=ADMIN_HEADERS
    )
    assert response.status_code == 200
    body = response.json()
    assert body["total"] == 1
    entry = body["items"][0]
    assert entry["column_code"] == "founder-voice"
    assert entry["changed_fields"]["feed_title"]["to"] == "创始人会客厅 第三季"


def test_audit_unknown_column_returns_404(client) -> None:
    response = client.get(
        "/api/admin/podcast/columns/missing/audit", headers=ADMIN_HEADERS
    )
    assert response.status_code == 404
