"""Photos and screenshots sent to Pablo (an invoice), made fit for Claude."""

from __future__ import annotations

import io
from typing import Literal

from PIL import Image, ImageOps

# Claude takes images up to 5 MB and scales anything larger than about this
# size down anyway; keep text legible but well inside the limit.
MAX_EDGE = 2000
MAX_BYTES = 4_500_000
ORIENTATION = 0x0112  # EXIF tag
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


def media_type(data: bytes) -> Literal["image/png", "image/jpeg"]:
    """image/png or image/jpeg, from the file's own bytes, not its name."""
    return "image/png" if data.startswith(PNG_SIGNATURE) else "image/jpeg"


def image_for_claude(data: bytes) -> bytes:
    """The image upright (phones store rotation apart), at most MAX_EDGE px a side.

    A PNG (usually a screenshot) stays a PNG so its text stays sharp, unless it
    is still too large once shrunk; then it becomes a JPEG like a photo.
    """
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as error:  # Pillow raises several kinds for a bad file
        raise ValueError("That image could not be opened; it may be damaged.") from error
    if image.format not in ("JPEG", "PNG"):
        raise ValueError(f"That file is a {image.format or 'unknown'} image, not a JPEG or PNG.")
    rotated = image.getexif().get(ORIENTATION, 1) != 1
    if len(data) <= MAX_BYTES and max(image.size) <= MAX_EDGE and not rotated:
        return data
    upright = ImageOps.exif_transpose(image) or image
    upright.thumbnail((MAX_EDGE, MAX_EDGE))
    if image.format == "PNG":
        out = io.BytesIO()
        upright.save(out, "PNG", optimize=True)
        if out.tell() <= MAX_BYTES:
            return out.getvalue()
    flat = upright.convert("RGB")
    if upright.mode in ("RGBA", "LA", "P"):
        # Transparent parts of a screenshot go white rather than black.
        background = Image.new("RGB", upright.size, "white")
        background.paste(upright.convert("RGBA"), mask=upright.convert("RGBA").getchannel("A"))
        flat = background
    for quality in (88, 80, 70, 60):
        out = io.BytesIO()
        flat.save(out, "JPEG", quality=quality, optimize=True)
        if out.tell() <= MAX_BYTES:
            return out.getvalue()
    raise ValueError("That image is too large even after shrinking it.")


# Product photos ------------------------------------------------------------------------

PHOTO_EDGE = 2400  # long side of a finished product photo: sharp on the website, light enough
PHOTO_QUALITY = 85
THUMB_EDGE = 512  # what Claude sees to tell products apart


def _upright_rgb(data: bytes) -> Image.Image:
    try:
        image = Image.open(io.BytesIO(data))
        image.load()
    except Exception as error:
        raise ValueError("That image could not be opened; it may be damaged.") from error
    upright = ImageOps.exif_transpose(image) or image
    if upright.mode in ("RGBA", "LA", "P"):
        rgba = upright.convert("RGBA")
        background = Image.new("RGB", rgba.size, "white")
        background.paste(rgba, mask=rgba.getchannel("A"))
        return background
    return upright.convert("RGB")


def optimise_photo(data: bytes) -> bytes:
    """A product photo for the website and Odoo: upright, sRGB JPEG, at most PHOTO_EDGE px.

    Camera metadata (location included) is dropped; the colour profile is kept.
    """
    profile = Image.open(io.BytesIO(data)).info.get("icc_profile")
    image = _upright_rgb(data)
    image.thumbnail((PHOTO_EDGE, PHOTO_EDGE), Image.Resampling.LANCZOS)
    out = io.BytesIO()
    extra = {"icc_profile": profile} if profile else {}
    image.save(out, "JPEG", quality=PHOTO_QUALITY, optimize=True, progressive=True, **extra)
    return out.getvalue()


def thumbnail(data: bytes) -> bytes:
    image = _upright_rgb(data)
    image.thumbnail((THUMB_EDGE, THUMB_EDGE))
    out = io.BytesIO()
    image.save(out, "JPEG", quality=75)
    return out.getvalue()
