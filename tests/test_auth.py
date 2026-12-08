"""S2-IAM boundary: fail-closed stub, identity, scope and role checks."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from app.main import create_app
from tests.conftest import (
    ADMIN_HEADERS,
    EDITOR_HEADERS,
    ORG_ID,
    SITE_ID,
    STUB_TOKEN,
    VIEWER_HEADERS,
    build_settings,
)


@pytest.mark.parametrize("headers", [ADMIN_HEADERS, EDITOR_HEADERS, VIEWER_HEADERS])
def test_podcast_roles_can_read(client, headers) -> None:
    response = client.get("/api/admin/podcast/columns", headers=headers)
    assert response.status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {"X-IAM-Stub-Token": STUB_TOKEN},
        {"X-Operator-Id": "op-1", "X-IAM-Stub-Token": STUB_TOKEN},
        {
            "X-Operator-Id": "op-1",
            "X-Org-Id": str(ORG_ID),
            "X-IAM-Stub-Token": STUB_TOKEN,
        },
        {
            "X-Operator-Id": "op-1",
            "X-Org-Id": str(ORG_ID),
            "X-Site-Id": str(SITE_ID),
            "X-Operator-Roles": "crm_admin",
            "X-IAM-Stub-Token": STUB_TOKEN,
        },
        {
            "X-Operator-Id": "op-1",
            "X-Org-Id": "not-a-uuid",
            "X-Site-Id": str(SITE_ID),
            "X-Operator-Roles": "podcast_admin",
            "X-IAM-Stub-Token": STUB_TOKEN,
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


def test_real_iam_mode_refuses_every_request(tmp_path) -> None:
    app = create_app(build_settings(tmp_path, iam_mode="real"))
    with TestClient(app) as test_client:
        response = test_client.get("/api/admin/podcast/columns", headers=ADMIN_HEADERS)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "iam_not_configured"


def test_stub_mode_without_configured_token_trusts_nothing(tmp_path) -> None:
    app = create_app(build_settings(tmp_path, iam_mode="stub", iam_stub_token=""))
    with TestClient(app) as test_client:
        response = test_client.get("/api/admin/podcast/columns", headers=ADMIN_HEADERS)
    assert response.status_code == 503
    assert response.json()["detail"]["code"] == "iam_not_configured"


def test_stub_mode_requires_matching_header_token(client) -> None:
    missing = {key: value for key, value in ADMIN_HEADERS.items() if key != "X-IAM-Stub-Token"}
    without_header = client.get("/api/admin/podcast/columns", headers=missing)
    assert without_header.status_code == 503

    wrong = {**ADMIN_HEADERS, "X-IAM-Stub-Token": "not-the-token"}
    with_wrong_token = client.get("/api/admin/podcast/columns", headers=wrong)
    assert with_wrong_token.status_code == 503

    correct = client.get("/api/admin/podcast/columns", headers=ADMIN_HEADERS)
    assert correct.status_code == 200