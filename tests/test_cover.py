"""Cover upload: server-side decode, dimension rules, storage safety."""

from __future__ import annotations

import io
import re
import struct
import zlib
from dataclasses import replace
from pathlib import Path

from PIL import Image
from sqlalchemy import select

from app.models import FeedRebuildJob, PodcastColumn, PodcastColumnAuditLog
from app.services.cover import probe_image_size, probe_jpeg_size, probe_png_size
from tests.conftest import ADMIN_HEADERS, EDITOR_HEADERS


def make_png(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (120, 30, 200)).save(buffer, "PNG")
    return buffer.getvalue()


def make_jpeg(width: int, height: int) -> bytes:
    buffer = io.BytesIO()
    Image.new("RGB", (width, height), (30, 120, 200)).save(buffer, "JPEG", quality=85)
    return buffer.getvalue()


def upload(client, path: str, filename: str, data: bytes, content_type: str, headers=None):
    return client.post(
        path,
        headers=headers or ADMIN_HEADERS,
        files={"file": (filename, data, content_type)},
    )


def stored_files(settings) -> list[Path]:
    return [item for item in Path(settings.media_root).rglob("*") if item.is_file()]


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
    assert body["feed_rebuild_mode"] == "queued"
    assert body["feed_rebuild_dispatched"] is True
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
    assert audit.changed_fields["_feed_rebuild"]["dispatched"] is True
    job = session.scalars(select(FeedRebuildJob)).one()
    assert job.reason == "cover_updated"
    assert job.status == "dispatched"
    assert job.payload["feed_image_key"] == body["feed_image_key"]


def test_stored_name_is_generated_by_the_server(client, settings, session) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "my-brand-cover.png",
        make_png(1400, 1400),
        "image/png",
    )
    assert response.status_code == 200, response.text
    filename = Path(response.json()["feed_image_key"]).name
    assert re.fullmatch(r"[0-9a-f]{32}\.png", filename), filename
    assert "my-brand-cover" not in response.json()["feed_image_key"]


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
    assert stored_files(settings) == []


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
        "large.jpg",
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
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "unsupported_type"


def test_cover_rejects_mime_spoofing(client, settings, session) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "cover.jpg",
        make_png(1600, 1600),
        "image/jpeg",
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "mime_mismatch"
    assert stored_files(settings) == []
    assert session.scalars(select(PodcastColumnAuditLog)).all() == []


def test_cover_rejects_non_image_bytes(client, settings) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "cover.png",
        b"this is not an image at all",
        "image/png",
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "undecodable"
    assert stored_files(settings) == []


def test_cover_rejects_oversized_upload(client, app, settings, session) -> None:
    app.state.settings = replace(settings, max_cover_bytes=1024)
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "cover.png",
        make_png(1400, 1400),
        "image/png",
    )
    assert response.status_code == 413
    assert response.json()["detail"]["code"] == "too_large"
    assert stored_files(settings) == []
    assert session.scalars(select(PodcastColumnAuditLog)).all() == []


def test_cover_rejects_path_traversal_filename(client, settings) -> None:
    response = upload(
        client,
        "/api/admin/podcast/columns/founder-voice/cover",
        "../../evil.png",
        make_png(1400, 1400),
        "image/png",
    )
    assert response.status_code == 400
    assert response.json()["detail"]["code"] == "invalid_filename"
    assert stored_files(settings) == []
    assert not (Path(settings.media_root).parent / "evil.png").exists()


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