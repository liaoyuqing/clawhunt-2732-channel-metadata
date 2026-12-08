"""Add Apple Podcasts feed metadata to podcast_columns.

The owner contact default is injected from PODCAST_FEED_OWNER_CONTACT at
migration time, so existing rows inherit the deployment-wide value without
ever hard-coding it in the repository.

Revision ID: 0002_feed_metadata
Revises: 0001_baseline
"""

from __future__ import annotations

import os
from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op

revision: str = "0002_feed_metadata"
down_revision: Union[str, None] = "0001_baseline"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("podcast_columns", sa.Column("feed_title", sa.String(length=255), nullable=True))
    op.add_column("podcast_columns", sa.Column("feed_description", sa.Text(), nullable=True))
    op.add_column("podcast_columns", sa.Column("feed_author", sa.String(length=255), nullable=True))
    op.add_column("podcast_columns", sa.Column("feed_owner_name", sa.String(length=255), nullable=True))
    op.add_column("podcast_columns", sa.Column("feed_owner_contact", sa.String(length=255), nullable=True))
    op.add_column(
        "podcast_columns",
        sa.Column("feed_category", sa.String(length=64), nullable=False, server_default="Business"),
    )
    op.add_column(
        "podcast_columns",
        sa.Column(
            "feed_subcategory", sa.String(length=64), nullable=True, server_default="Entrepreneurship"
        ),
    )
    op.add_column(
        "podcast_columns",
        sa.Column("feed_explicit", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.add_column("podcast_columns", sa.Column("feed_copyright", sa.String(length=255), nullable=True))
    op.add_column("podcast_columns", sa.Column("feed_image_key", sa.String(length=512), nullable=True))
    op.add_column(
        "podcast_columns",
        sa.Column(
            "default_distribution_channels",
            sa.JSON(),
            nullable=False,
            server_default=sa.text("'[\"apple_podcasts\"]'"),
        ),
    )
    op.create_check_constraint(
        "ck_podcast_columns_feed_description_len",
        "podcast_columns",
        "feed_description IS NULL OR length(feed_description) <= 4000",
    )

    contact = os.environ.get("PODCAST_FEED_OWNER_CONTACT", "")
    if contact:
        op.execute(
            sa.text(
                "UPDATE podcast_columns SET feed_owner_contact = :contact "
                "WHERE feed_owner_contact IS NULL"
            ).bindparams(contact=contact)
        )


def downgrade() -> None:
    op.drop_constraint(
        "ck_podcast_columns_feed_description_len", "podcast_columns", type_="check"
    )
    op.drop_column("podcast_columns", "default_distribution_channels")
    op.drop_column("podcast_columns", "feed_image_key")
    op.drop_column("podcast_columns", "feed_copyright")
    op.drop_column("podcast_columns", "feed_explicit")
    op.drop_column("podcast_columns", "feed_subcategory")
    op.drop_column("podcast_columns", "feed_category")
    op.drop_column("podcast_columns", "feed_owner_contact")
    op.drop_column("podcast_columns", "feed_owner_name")
    op.drop_column("podcast_columns", "feed_author")
    op.drop_column("podcast_columns", "feed_description")
    op.drop_column("podcast_columns", "feed_title")
