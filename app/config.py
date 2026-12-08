"""Runtime configuration.

Every value is read from the environment only; nothing is hard-coded for a
deployment.  Secrets (the feed owner contact) live here and are never returned
by the admin API.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from functools import lru_cache

DEFAULT_DATABASE_URL = "sqlite:///./var/podcast_columns.db"


@dataclass(frozen=True)
class Settings:
    database_url: str
    feed_owner_name: str
    feed_owner_contact: str
    feed_owner_email: str
    feed_public_base_url: str
    media_root: str
    media_url_prefix: str = "/media"
    feed_rebuild_mode: str = "queued"
    max_cover_bytes: int = 10 * 1024 * 1024

    @property
    def owner_contact_configured(self) -> bool:
        return bool((self.feed_owner_contact or self.feed_owner_email).strip())

    @property
    def owner_email(self) -> str:
        if self.feed_owner_email:
            return self.feed_owner_email
        contact = self.feed_owner_contact or ""
        return contact if "@" in contact else ""


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        database_url=os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL),
        feed_owner_name=os.environ.get("PODCAST_FEED_OWNER_NAME", ""),
        feed_owner_contact=os.environ.get("PODCAST_FEED_OWNER_CONTACT", ""),
        feed_owner_email=os.environ.get("PODCAST_FEED_OWNER_EMAIL", ""),
        feed_public_base_url=os.environ.get(
            "PODCAST_FEED_PUBLIC_BASE_URL", "https://feeds.example.com"
        ).rstrip("/"),
        media_root=os.environ.get("PODCAST_MEDIA_ROOT", "./var/media"),
        media_url_prefix=os.environ.get("PODCAST_MEDIA_URL_PREFIX", "/media"),
        feed_rebuild_mode=os.environ.get("FEED_REBUILD_MODE", "queued"),
        max_cover_bytes=int(os.environ.get("PODCAST_COVER_MAX_BYTES", str(10 * 1024 * 1024))),
    )


def reset_settings_cache() -> None:
    get_settings.cache_clear()
