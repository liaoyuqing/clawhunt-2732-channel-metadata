"""Apple Podcasts compatible RSS rendering.

Episodes are out of scope for this work order (S6-POD-033 owns episode
publishing); the channel-level tags are complete so the feed is accepted by
directory validators.
"""

from __future__ import annotations

from datetime import datetime, timezone
from email.utils import format_datetime
from xml.sax.saxutils import escape, quoteattr

from ..apple_categories import DEFAULT_CATEGORY, DEFAULT_SUBCATEGORY
from ..config import Settings
from ..models import PodcastColumn

ITUNES_NS = "http://www.itunes.com/dtds/podcast-1.0.dtd"
ATOM_NS = "http://www.w3.org/2005/Atom"


def feed_url_for(column: PodcastColumn, settings: Settings) -> str:
    return (
        settings.feed_public_base_url
        + "/api/podcast/orgs/"
        + str(column.org_id)
        + "/columns/"
        + column.code
        + "/feed.xml"
    )


def image_url_for(column: PodcastColumn, settings: Settings) -> str | None:
    if not column.feed_image_key:
        return None
    return settings.feed_public_base_url + settings.media_url_prefix + "/" + column.feed_image_key


def build_feed_xml(column: PodcastColumn, settings: Settings, now: datetime | None = None) -> str:
    title = column.feed_title or column.name
    description = column.feed_description or column.summary or ""
    author = column.feed_author or settings.feed_owner_name or column.name
    owner_name = column.feed_owner_name or settings.feed_owner_name or column.name
    contact = column.feed_owner_contact or settings.feed_owner_contact
    owner_email = contact if contact and "@" in contact else settings.owner_email
    category = column.feed_category or DEFAULT_CATEGORY
    subcategory = column.feed_subcategory
    self_url = feed_url_for(column, settings)
    site_url = settings.feed_public_base_url + "/podcast/" + column.code
    image_url = image_url_for(column, settings)
    built = now or datetime.now(timezone.utc)

    parts: list[str] = []
    parts.append('<?xml version="1.0" encoding="UTF-8"?>')
    parts.append('<rss version="2.0" xmlns:itunes="' + ITUNES_NS + '" xmlns:atom="' + ATOM_NS + '">')
    parts.append("<channel>")
    parts.append("<title>" + escape(title) + "</title>")
    parts.append("<link>" + escape(site_url) + "</link>")
    parts.append("<description>" + escape(description) + "</description>")
    parts.append('<atom:link href=' + quoteattr(self_url) + ' rel="self" type="application/rss+xml" />')
    parts.append("<language>zh-CN</language>")
    parts.append("<lastBuildDate>" + format_datetime(built) + "</lastBuildDate>")
    parts.append("<generator>podcast-column-settings/1.0</generator>")
    parts.append("<itunes:author>" + escape(author) + "</itunes:author>")
    parts.append("<itunes:summary>" + escape(description) + "</itunes:summary>")
    parts.append(
        "<itunes:owner><itunes:name>"
        + escape(owner_name)
        + "</itunes:name>"
        + ("<itunes:email>" + escape(owner_email) + "</itunes:email>" if owner_email else "")
        + "</itunes:owner>"
    )
    if image_url:
        parts.append("<itunes:image href=" + quoteattr(image_url) + " />")
    parts.append("<itunes:explicit>" + ("true" if column.feed_explicit else "false") + "</itunes:explicit>")
    parts.append(
        "<itunes:category text="
        + quoteattr(category)
        + ">"
        + ("<itunes:category text=" + quoteattr(subcategory) + " />" if subcategory else "")
        + "</itunes:category>"
    )
    if column.feed_copyright:
        parts.append("<copyright>" + escape(column.feed_copyright) + "</copyright>")
    parts.append("</channel>")
    parts.append("</rss>")
    return "".join(parts)
