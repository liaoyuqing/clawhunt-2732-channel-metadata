"""S2-IAM stub boundary: identity, scope and role checks."""

from __future__ import annotations

import pytest

from tests.conftest import ADMIN_HEADERS, EDITOR_HEADERS, ORG_ID, SITE_ID, VIEWER_HEADERS


@pytest.mark.parametrize("headers", [ADMIN_HEADERS, EDITOR_HEADERS, VIEWER_HEADERS])
def test_podcast_roles_can_read(client, headers) -> None:
    response = client.get("/api/admin/podcast/columns", headers=headers)
    assert response.status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"X-Operator-Id": "op-1"},
        {"X-Operator-Id": "op-1", "X-Org-Id": str(ORG_ID)},
        {
            "X-Operator-Id": "op-1",
            "X-Org-Id": str(ORG_ID),
            "X-Site-Id": str(SITE_ID),
            "X-Operator-Roles": "crm_admin",
        },
        {
            "X-Operator-Id": "op-1",
            "X-Org-Id": "not-a-uuid",
            "X-Site-Id": str(SITE_ID),
            "X-Operator-Roles": "podcast_admin",
        },
    ],
)
def test_incomplete_or_unknown_identity_is_rejected(client, headers) -> None:
    response = client.get("/api/admin/podcast/columns", headers=headers)
    assert response.status_code in (401, 403)


def test_admin_role_wins_over_editor_when_both_present(client) -> None:
    headers = {
        **ADMIN_HEADERS,
        "X-Operator-Roles": "podcast_editor,podcast_admin",
    }
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=headers,
        json={"feed_title": "双角色修改"},
    )
    assert response.status_code == 200
