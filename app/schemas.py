"""Request and response models for the column settings API."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .apple_categories import DISTRIBUTION_CHANNELS, is_valid_category

DistributionChannel = Literal["apple_podcasts", "spotify", "xiaoyuzhou", "rss_self_hosted"]


class FeedCategoryIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    primary: str = Field(min_length=1, max_length=64)
    subcategory: str | None = Field(default=None, max_length=64)

    @model_validator(mode="after")
    def check_apple_category(self) -> "FeedCategoryIn":
        if not is_valid_category(self.primary, self.subcategory):
            raise ValueError(
                "category must be a primary/subcategory pair from the Apple Podcasts table"
            )
        return self


class FeedCategoryOut(BaseModel):
    primary: str
    subcategory: str | None


class ColumnPatch(BaseModel):
    """Partial update.

    The feed owner contact is writable per column (<=255 characters); the
    environment value is only the default applied when a row is created or
    backfilled by migration.  Responses never echo the plaintext, only the
    configured flag, and the audit trail stores a masked marker.
    """

    model_config = ConfigDict(extra="forbid")

    feed_title: str | None = Field(default=None, max_length=255)
    feed_description: str | None = Field(default=None, max_length=4000)
    feed_author: str | None = Field(default=None, max_length=255)
    feed_owner_name: str | None = Field(default=None, max_length=255)
    feed_owner_contact: str | None = Field(default=None, max_length=255)
    feed_category: FeedCategoryIn | None = None
    feed_explicit: bool | None = None
    feed_copyright: str | None = Field(default=None, max_length=255)
    feed_image_key: str | None = Field(default=None, max_length=512)
    default_distribution_channels: list[DistributionChannel] | None = Field(
        default=None, min_length=1, max_length=8
    )

    @model_validator(mode="after")
    def reject_null_for_required_fields(self) -> "ColumnPatch":
        provided = self.model_fields_set
        if "feed_category" in provided and self.feed_category is None:
            raise ValueError("feed_category cannot be cleared")
        if "feed_explicit" in provided and self.feed_explicit is None:
            raise ValueError("feed_explicit cannot be cleared")
        if (
            "default_distribution_channels" in provided
            and self.default_distribution_channels is None
        ):
            raise ValueError("default_distribution_channels cannot be cleared")
        return self

    def changed_columns(self) -> dict[str, object]:
        """Flatten the patch into database column values."""

        values: dict[str, object] = {}
        for key in self.model_fields_set:
            value = getattr(self, key)
            if key == "feed_category":
                assert value is not None
                values["feed_category"] = value.primary
                values["feed_subcategory"] = value.subcategory
            elif key == "default_distribution_channels":
                values[key] = list(value or [])
            elif key == "feed_owner_contact":
                contact = value.strip() if isinstance(value, str) else ""
                values[key] = contact or None
            else:
                values[key] = value
        return values


class ColumnOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    org_id: uuid.UUID
    site_id: uuid.UUID
    code: str
    name: str
    summary: str | None
    status: str
    feed_title: str | None
    feed_description: str | None
    feed_author: str | None
    feed_owner_name: str | None
    feed_owner_contact_configured: bool
    feed_category: FeedCategoryOut
    feed_explicit: bool
    feed_copyright: str | None
    feed_image_key: str | None
    feed_image_url: str | None
    default_distribution_channels: list[str]
    feed_url: str
    updated_at: datetime
    updated_by: str | None
    last_audit_id: uuid.UUID | None = None


class ColumnListOut(BaseModel):
    items: list[ColumnOut]
    total: int


class ColumnUpdateOut(ColumnOut):
    audit_id: uuid.UUID
    feed_rebuild_job_id: uuid.UUID
    feed_rebuild_mode: str
    feed_rebuild_dispatched: bool
    feed_rebuild_target: str | None = None


class CategoryTableOut(BaseModel):
    categories: list[dict[str, object]]
    default_primary: str
    default_subcategory: str


class AuditLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    column_code: str
    actor_id: str
    actor_roles: str
    action: str
    changed_fields: dict[str, object]
    request_id: str | None
    feed_rebuild_job_id: uuid.UUID | None
    created_at: datetime


class AuditLogListOut(BaseModel):
    items: list[AuditLogOut]
    total: int
