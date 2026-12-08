"""Cover upload: dimension probing, square/range rules and audit trail."""

from __future__ import annotations

import struct
import zlib
from pathlib import Path

from sqlalchemy import select

from app.models import FeedRebuildJob, PodcastColumn, PodcastColumnAuditLog
from app.services.cover import probe_image_size, probe_jpeg_size, probe_png_size
from tests.conftest import ADMIN_HEADERS, EDITOR_HEADERS


def make_png(width: int, height: int) -> bytes:
    def chunk(kind: bytes, payload: bytes) -> bytes:
        return (
            struct.pack(">I", len(payload))
            + kind
            + payload
            + struct.pack(">I", zlib.crc32(kind + payload) & 0xFFFFFFFF)
        )

    header = struct.pack(">IIBBBBB", width, height, 8, 0, 0, 0, 0)
    rows = b"".join(b"\x00" + b"\x80" * width for _ in range(height))
    return (
        b"\x89PNG\r\n\x1a\n"
        + chunk(b"IHDR", header)
        + chunk(b"IDAT", zlib.compress(rows))
        + chunk(b"IEND", b"")
    )


def make_jpeg(width: int, height: int) -> bytes:
    app0 = (
        b"\xff\xe0"
        + (16).to_bytes(2, "big")
        + b"JFIF\x00\x01\x01\x00\x00\x01\x00\x01\x00\x00"
    )
    sof = (
        b"\xff\xc0"
        + (17).to_bytes(2, "big")
        + b"\x08"
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
        + b"\x03\x01\x11\x00\x02\x11\x01\x03\x11\x01"
    )
    return b"\xff\xd8" + app0 + sof + b"\xff\xd9"


def upload(client, path: str, filename: str, data: bytes, content_type: str, headers=None):
    return client.post(
        path,
        headers=headers or ADMIN_HEADERS,
        files={"file": (filename, data, content_type)},
    )


def test_probe_helpers_read_dimensions() -> None:
    assert probe_png_size(make_png(1400, 1400)) == (1400, 1400)
    assert probe_jpeg_size(make_jpeg(3000, 3000)) == (3000, 3000)
    assert probe_image_size(b"not an image") is None


def test_valid_square_cover_is_stored(client, settings, session) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "cover.png",
        make_png(1600, 1600),
        "image/png",
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["feed_image_key"]
    assert body["feed_image_url"].endswith(".png")
    assert body["audit_id"]
    stored = session.scalars(
        select(PodcastColumn).where(PodcastColumn.code == "founder-voice")
    ).one()
    assert stored.feed_image_key == body["feed_image_key"]
    media_file = Path(settings.media_root) / body["feed_image_key"]
    assert media_file.is_file()

    audit = session.scalars(
        select(PodcastColumnAuditLog).where(PodcastColumnAuditLog.action == "cover_upload")
    ).one()
    assert audit.changed_fields["feed_image_key"]["to"] == body["feed_image_key"]
    job = session.scalars(select(FeedRebuildJob)).one()
    assert job.reason == "cover_updated"
    assert job.payload["feed_image_key"] == body["feed_image_key"]


def test_non_square_cover_is_rejected(client, settings, session) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "cover.png",
        make_png(1600, 1200),
        "image/png",
    )
    assert response.status_code == 422
    detail = response.json()["detail"]
    assert detail["code"] == "not_square"
    assert session.scalars(select(PodcastColumnAuditLog)).all() == []
    assert list(Path(settings.media_root).rglob("*.png")) == []


def test_cover_out_of_range_is_rejected(client) -> None:
    too_small = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "small.png",
        make_png(1000, 1000),
        "image/png",
    )
    assert too_small.status_code == 422
    assert too_small.json()["detail"]["code"] == "out_of_range"

    too_large = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "large.png",
        make_jpeg(3100, 3100),
        "image/jpeg",
    )
    assert too_large.status_code == 422
    assert too_large.json()["detail"]["code"] == "out_of_range"


def test_cover_rejects_unsupported_type(client) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "cover.gif",
        b"GIF89a",
        "image/gif",
    )
    assert response.status_code == 422
    assert response.json()["detail"]["code"] == "unsupported_type"


def test_cover_requires_admin(client) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "cover.png",
        make_png(1400, 1400),
        "image/png",
        headers=EDITOR_HEADERS,
    )
    assert response.status_code == 403
