"""Integration: the rendered feed follows stored channel metadata."""

from __future__ import annotations

import xml.etree.ElementTree as ET

from tests.conftest import ADMIN_HEADERS, ORG_ID

ITUNES = "{http://www.itunes.com/dtds/podcast-1.0.dtd}"


def feed_url(code: str = "founder-voice") -> str:
    return "/api/podcast/orgs/" + str(ORG_ID) + "/columns/" + code + "/feed.xml"


def parse_feed(client, code: str = "founder-voice") -> ET.Element:
    response = client.get(feed_url(code))
    assert response.status_code == 200, response.text
    assert response.headers["content-type"].startswith("application/rss+xml")
    return ET.fromstring(response.content)


def test_feed_renders_channel_metadata(client) -> None:
    root = parse_feed(client)
    channel = root.find("channel")
    assert channel is not None
    assert channel.findtext("title") == "创始人会客厅"
    assert channel.findtext(ITUNES + "author") == "内容中心"
    assert channel.findtext(ITUNES + "explicit") == "false"
    owner = channel.find(ITUNES + "owner")
    assert owner is not None
    assert owner.findtext(ITUNES + "name") == "内容中心"
    assert owner.findtext(ITUNES + "email") == "owner@example.com"
    category = channel.find(ITUNES + "category")
    assert category is not None
    assert category.get("text") == "Business"
    nested = category.find(ITUNES + "category")
    assert nested is not None
    assert nested.get("text") == "Entrepreneurship"


def test_feed_channel_title_follows_patch(client) -> None:
    before = parse_feed(client).find("channel")
    assert before is not None
    assert before.findtext("title") == "创始人会客厅"

    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={
            "feed_title": "创始人会客厅 第二季",
            "feed_description": "第二季聚焦产业协同。",
            "feed_explicit": True,
            "feed_copyright": "示例内容，仅用于演示",
        },
    )
    assert response.status_code == 200, response.text

    channel = parse_feed(client).find("channel")
    assert channel is not None
    assert channel.findtext("title") == "创始人会客厅 第二季"
    assert channel.findtext("description") == "第二季聚焦产业协同。"
    assert channel.findtext(ITUNES + "explicit") == "true"
    assert channel.findtext("copyright") == "示例内容，仅用于演示"


def test_feed_category_change_is_visible(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/industry-radar",
        headers=ADMIN_HEADERS,
        json={"feed_category": {"primary": "Technology", "subcategory": None}},
    )
    assert response.status_code == 200, response.text
    channel = parse_feed(client, "industry-radar").find("channel")
    assert channel is not None
    category = channel.find(ITUNES + "category")
    assert category is not None
    assert category.get("text") == "Technology"
    assert category.find(ITUNES + "category") is None


def test_feed_escapes_xml_special_characters(client) -> None:
    response = client.patch(
        "/api/admin/podcast/columns/founder-voice",
        headers=ADMIN_HEADERS,
        json={"feed_title": "A & B <test>"},
    )
    assert response.status_code == 200, response.text
    xml_text = client.get(feed_url()).text
    assert "A &amp; B &lt;test&gt;" in xml_text
    channel = parse_feed(client).find("channel")
    assert channel is not None
    assert channel.findtext("title") == "A & B <test>"


def test_feed_unknown_column_returns_404(client) -> None:
    response = client.get(feed_url("missing-column"))
    assert response.status_code == 404

    wrong_org = client.get(
        "/api/podcast/orgs/33333333-3333-4333-8333-333333333333/columns/founder-voice/feed.xml"
    )
    assert wrong_org.status_code == 404
