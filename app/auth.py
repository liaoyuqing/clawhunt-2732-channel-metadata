"""S2-IAM integration stub.

The real work order S2-IAM issues access tokens and resolves organisation /
site scope.  Until it lands, this module accepts the same claims through
trusted gateway headers.  Replacing it means implementing principal_from_token
and dropping the header dependency; the rest of the service only sees
Principal.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Annotated

from fastapi import Depends, Header, HTTPException, status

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


def _parse_uuid(value: str, header_name: str) -> uuid.UUID:
    try:
        return uuid.UUID(value)
    except (ValueError, AttributeError) as exc:  # pragma: no cover - defensive
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=header_name + " is not a valid identifier",
        ) from exc


def get_principal(
    x_operator_id: Annotated[str | None, Header(alias="X-Operator-Id")] = None,
    x_operator_roles: Annotated[str | None, Header(alias="X-Operator-Roles")] = None,
    x_org_id: Annotated[str | None, Header(alias="X-Org-Id")] = None,
    x_site_id: Annotated[str | None, Header(alias="X-Site-Id")] = None,
) -> Principal:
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
