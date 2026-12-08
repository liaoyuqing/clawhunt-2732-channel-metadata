"""Deterministic demo seed built from fictional data only."""

from __future__ import annotations

import uuid

from sqlalchemy.orm import Session

from .config import Settings
from .models import PodcastColumn

DEMO_ORG_ID = uuid.UUID("0b6f7c2e-3a41-4d58-9c1e-6f2a8d4b7e10")
DEMO_SITE_ID = uuid.UUID("3d2c1b0a-9f8e-4d7c-b6a5-142536475869")
DEMO_COLUMNS: tuple[dict[str, object], ...] = (
    {
        "code": "founder-voice",
        "name": "创始人会客厅",
        "summary": "每期邀请一位会员企业创始人，聊产业选择与经营方法。",
        "feed_title": "创始人会客厅",
        "feed_description": "一档面向会员企业创始人的访谈栏目，记录真实的经营判断与产业观察。",
        "feed_author": "会员空间内容中心",
        "feed_owner_name": "内容中心",
        "feed_category": "Business",
        "feed_subcategory": "Entrepreneurship",
        "feed_explicit": False,
        "feed_copyright": "示例内容，仅用于演示",
        "default_distribution_channels": ["apple_podcasts", "spotify"],
    },
    {
        "code": "industry-radar",
        "name": "产业雷达",
        "summary": "每周梳理一条产业链的关键变化与机会点。",
        "feed_title": "产业雷达",
        "feed_description": "用十分钟讲清一条产业链本周发生的变化，以及它对会员企业的意义。",
        "feed_author": "会员空间研究组",
        "feed_owner_name": "研究组",
        "feed_category": "Business",
        "feed_subcategory": "Investing",
        "feed_explicit": False,
        "feed_copyright": "示例内容，仅用于演示",
        "default_distribution_channels": ["apple_podcasts"],
    },
    {
        "code": "member-stories",
        "name": "会员故事",
        "summary": "记录会员企业之间的合作与资源对接故事。",
        "feed_title": "会员故事",
        "feed_description": "会员企业之间的合作、资源对接与共同成长的短纪录片式栏目。",
        "feed_author": "会员空间社群组",
        "feed_owner_name": "社群组",
        "feed_category": "Society & Culture",
        "feed_subcategory": "Documentary",
        "feed_explicit": False,
        "feed_copyright": "示例内容，仅用于演示",
        "default_distribution_channels": ["apple_podcasts", "xiaoyuzhou", "rss_self_hosted"],
    },
)


def seed_demo(
    session: Session,
    settings: Settings,
    org_id: uuid.UUID = DEMO_ORG_ID,
    site_id: uuid.UUID = DEMO_SITE_ID,
) -> list[PodcastColumn]:
    created: list[PodcastColumn] = []
    for payload in DEMO_COLUMNS:
        exists = (
            session.query(PodcastColumn)
            .filter(
                PodcastColumn.org_id == org_id,
                PodcastColumn.site_id == site_id,
                PodcastColumn.code == payload["code"],
            )
            .first()
        )
        if exists is not None:
            created.append(exists)
            continue
        column = PodcastColumn(
            org_id=org_id,
            site_id=site_id,
            status="published",
            created_by="seed",
            updated_by="seed",
            feed_owner_contact=settings.feed_owner_contact or None,
            **payload,
        )
        session.add(column)
        created.append(column)
    session.commit()
    return created
