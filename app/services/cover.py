"""Cover image probing and iTunes cover rules.

Apple Podcasts requires a square cover between 1400 and 3000 pixels per side.
The browser checks this before uploading; the API checks it again so a crafted
request cannot store an invalid image.
"""

from __future__ import annotations

import struct

MIN_COVER_SIDE = 1400
MAX_COVER_SIDE = 3000
ALLOWED_CONTENT_TYPES = frozenset({"image/png", "image/jpeg"})

_JPEG_SOF_MARKERS = frozenset(
    {0xC0, 0xC1, 0xC2, 0xC3, 0xC5, 0xC6, 0xC7, 0xC9, 0xCA, 0xCB, 0xCD, 0xCE, 0xCF}
)


class CoverValidationError(ValueError):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code
        self.message = message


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


def validate_cover(data: bytes, content_type: str | None, max_bytes: int) -> tuple[int, int]:
    if content_type not in ALLOWED_CONTENT_TYPES:
        raise CoverValidationError(
            "unsupported_type", "cover must be a PNG or JPEG image"
        )
    if not data:
        raise CoverValidationError("empty_file", "cover file is empty")
    if len(data) > max_bytes:
        raise CoverValidationError("too_large", "cover file exceeds the allowed size")
    size = probe_image_size(data)
    if size is None:
        raise CoverValidationError("undecodable", "cover file is not a readable PNG or JPEG")
    width, height = size
    if width != height:
        raise CoverValidationError(
            "not_square", "cover must be square, received " + str(width) + "x" + str(height)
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
        )
    return width, height
