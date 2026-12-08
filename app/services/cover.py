"""Cover image validation and storage rules.

Apple Podcasts requires a square cover between 1400 and 3000 pixels per side.
The browser checks this before uploading; the API decodes the bytes with
Pillow so a crafted request cannot store a disguised or malformed file.
The stored file name is always generated server-side (UUID + detected
extension); the client supplied filename is never used as a path.
"""

from __future__ import annotations

import io
import struct
from dataclasses import dataclass

from PIL import Image, UnidentifiedImageError

MIN_COVER_SIDE = 1400
MAX_COVER_SIDE = 3000
ALLOWED_CONTENT_TYPES = frozenset({"image/png", "image/jpeg", "image/webp"})

# Pillow format name -> (canonical content type, extension)
FORMAT_MAP: dict[str, tuple[str, str]] = {
    "PNG": ("image/png", ".png"),
    "JPEG": ("image/jpeg", ".jpg"),
    "WEBP": ("image/webp", ".webp"),
}

_JPEG_SOF_MARKERS = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)


class CoverValidationError(ValueError):
    def __init__(self, code: str, message: str, http_status: int = 400) -> None:
        super().__init__(message)
        self.code = code
        self.message = message
        self.http_status = http_status


@dataclass(frozen=True)
class CoverResult:
    width: int
    height: int
    extension: str
    content_type: str


def _normalise_content_type(content_type: str | None) -> str:
    return (content_type or "").split(";", 1)[0].strip().lower()


def probe_png_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n":
        return None
    width, height = struct.unpack(">II", data[16:24])
    return int(width), int(height)


def probe_jpeg_size(data: bytes) -> tuple[int, int] | None:
    if len(data) < 4 or data[0:2] != b"\xff\xd8":
        return None
    index = 2
    length = len(data)
    while index + 3 < length:
        if data[index] != 0xFF:
            index += 1
            continue
        marker = data[index + 1]
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
            index += 2
            continue
        if index + 4 > length:
            return None
        segment_length = int.from_bytes(data[index + 2 : index + 4], "big")
        if segment_length < 2:
            return None
        if marker in _JPEG_SOF_MARKERS:
            if index + 9 > length:
                return None
            height = int.from_bytes(data[index + 5 : index + 7], "big")
            width = int.from_bytes(data[index + 7 : index + 9], "big")
            return width, height
        index += 2 + segment_length
    return None


def probe_image_size(data: bytes) -> tuple[int, int] | None:
    return probe_png_size(data) or probe_jpeg_size(data)


def decode_cover(data: bytes) -> tuple[int, int, str, str]:
    """Return (width, height, canonical content type, extension)."""

    if not data:
        raise CoverValidationError("empty_file", "cover file is empty")
    try:
        with Image.open(io.BytesIO(data)) as image:
            image.verify()
        with Image.open(io.BytesIO(data)) as image:
            width, height = image.size
            detected = (image.format or "").upper()
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError) as exc:
        raise CoverValidationError(
            "undecodable", "cover file is not a decodable image"
        ) from exc
    except Image.DecompressionBombError as exc:  # pragma: no cover - Pillow guard
        raise CoverValidationError("undecodable", "cover image is too large to decode") from exc

    mapped = FORMAT_MAP.get(detected)
    if mapped is None:
        raise CoverValidationError(
            "unsupported_format",
            "cover must be PNG, JPEG or WebP, detected " + (detected or "unknown"),
        )
    return width, height, mapped[0], mapped[1]


def validate_cover(data: bytes, content_type: str | None, max_bytes: int) -> CoverResult:
    declared = _normalise_content_type(content_type)
    if declared not in ALLOWED_CONTENT_TYPES:
        raise CoverValidationError(
            "unsupported_type", "cover must be image/png, image/jpeg or image/webp"
        )
    if not data:
        raise CoverValidationError("empty_file", "cover file is empty")
    if len(data) > max_bytes:
        raise CoverValidationError(
            "too_large", "cover file exceeds the allowed size", http_status=413
        )

    width, height, detected_type, extension = decode_cover(data)
    if declared != detected_type:
        raise CoverValidationError(
            "mime_mismatch",
            "declared " + declared + " but the file decodes as " + detected_type,
        )
    if width != height:
        raise CoverValidationError(
            "not_square",
            "cover must be square, received " + str(width) + "x" + str(height),
            http_status=422,
        )
    if width < MIN_COVER_SIDE or width > MAX_COVER_SIDE:
        raise CoverValidationError(
            "out_of_range",
            "cover side must be between "
            + str(MIN_COVER_SIDE)
            + " and "
            + str(MAX_COVER_SIDE)
            + " pixels, received "
            + str(width),
            http_status=422,
        )
    return CoverResult(
        width=width, height=height, extension=extension, content_type=detected_type
    )