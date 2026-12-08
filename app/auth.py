"""S2-IAM boundary.  Fail-closed until the real work order lands.

The default mode is ``real``: identity headers are never trusted and every
request gets ``503 iam_not_configured`` until the gateway integration is
installed.  A local/staging deployment may opt into ``IAM_MODE=stub``, and
only then are the gateway style headers accepted - and only when the request
also carries ``X-IAM-Stub-Token`` equal to ``IAM_STUB_TOKEN``.  With no stub
token configured the stub mode trusts nothing at all.
"""

from __future__ import annotations

import hmac
import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, Request, status

from .config import Settings
from .deps import get_settings_from_app

ROLE_ADMIN = "podcast_admin"
ROLE_EDITOR = "podcast_editor"
ROLE_VIEWER = "podcast_viewer"
PODCAST_ROLES = frozenset({ROLE_ADMIN, ROLE_EDITOR, ROLE_VIEWER})


@dataclass(frozen=True)
class Principal:
    operator_id: str
    org_id: uuid.UUID
    site_id: uuid.UUID
    roles: frozenset[str]

    def has_role(self, role: str) -> bool:
        return role in self.roles


def _not_configured(message: str) -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        detail={"code": "iam_not_configured", "message": message},
    )


def _parse_uuid(value: str, header_name: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError) as exc:  # pragma: no cover - defensive
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=header_name + " is not a valid identifier",
        ) from exc


def _assert_stub_authorised(settings: Settings, stub_token: str | None) -> None:
    """Only an explicitly stubbed deployment with a matching token may pass."""

    if (settings.iam_mode or "real").strip().lower() != "stub":
        raise _not_configured(
            "IAM_MODE=real: connect the S2-IAM gateway before enabling this service"
        )
    expected = settings.iam_stub_token or ""
    if not expected:
        raise _not_configured("IAM_STUB_TOKEN is not configured; stub mode trusts no header")
    if not stub_token or not hmac.compare_digest(str(stub_token), expected):
        raise _not_configured("missing or invalid X-IAM-Stub-Token")


def get_principal(
    request: Request,
    settings: Annotated[Settings, Depends(get_settings_from_app)],
    x_iam_stub_token: Annotated[str | None, Header(alias="X-IAM-Stub-Token")] = None,
    x_operator_id: Annotated[str | None, Header(alias="X-Operator-Id")] = None,
    x_operator_roles: Annotated[str | None, Header(alias="X-Operator-Roles")] = None,
    x_org_id: Annotated[str | None, Header(alias="X-Org-Id")] = None,
    x_site_id: Annotated[str | None, Header(alias="X-Site-Id")] = None,
) -> Principal:
    _assert_stub_authorised(settings, x_iam_stub_token)
    if not x_operator_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="operator identity is required",
        )
    if not x_org_id or not x_site_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="organisation and site scope are required",
        )
    roles = frozenset(part.strip() for part in (x_operator_roles or "").split(",") if part.strip())
    if not roles & PODCAST_ROLES:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="no podcast role assigned to this operator",
        )
    return Principal(
        operator_id=x_operator_id,
        org_id=_parse_uuid(x_org_id, "X-Org-Id"),
        site_id=_parse_uuid(x_site_id, "X-Site-Id"),
        roles=roles,
    )


def require_podcast_admin(
    principal: Annotated[Principal, Depends(get_principal)],
) -> Principal:
    if not principal.has_role(ROLE_ADMIN):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="podcast_admin role is required",
        )
    return principal


def request_id_of(
    x_request_id: Annotated[str | None, Header(alias="X-Request-Id")] = None,
) -> str | None:
    return x_request_id