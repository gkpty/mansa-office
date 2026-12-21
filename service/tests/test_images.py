"""JPEG attachments: accepted, made upright and small enough, sent as an image."""

from __future__ import annotations

import base64
import io

import pytest
from PIL import Image

from mansa_agents.claude.reader import content_blocks
from mansa_agents.files.images import MAX_BYTES, MAX_EDGE, image_for_claude, media_type
from mansa_agents.purchasing.intake import file_content, file_kind


def photo(width: int, height: int, *, orientation: int | None = None, noise: bool = False) -> bytes:
    image = (
        Image.effect_noise((width, height), 100).convert("RGB")
        if noise
        else Image.new("RGB", (width, height), "white")
    )
    exif = Image.Exif()
    if orientation:
        exif[0x0112] = orientation
    out = io.BytesIO()
    image.save(out, "JPEG", quality=100, exif=exif)
    return out.getvalue()


def test_jpg_jpeg_and_png_are_accepted() -> None:
    assert {file_kind(n) for n in ("Invoice.JPG", "pi.jpeg", "screenshot.png")} == {"image"}
    with pytest.raises(ValueError, match="JPEG"):
        file_kind("photo.heic")


def test_a_small_upright_photo_is_sent_as_it_is() -> None:
    data = photo(800, 600)
    assert image_for_claude(data) == data


def test_a_large_phone_photo_is_shrunk_and_turned_upright() -> None:
    data = photo(4000, 3000, orientation=6, noise=True)  # taken with the phone on its side
    assert len(data) > MAX_BYTES
    out = Image.open(io.BytesIO(image_for_claude(data)))
    assert max(out.size) <= MAX_EDGE
    assert out.size[1] > out.size[0]  # portrait once rotated
    assert len(file_content("image", data)) <= MAX_BYTES


def test_a_damaged_jpeg_is_refused() -> None:
    with pytest.raises(ValueError, match="could not be opened"):
        image_for_claude(b"not a photo")


def test_a_photo_goes_to_claude_as_an_image() -> None:
    data = photo(100, 100)
    blocks = content_blocks("image", data, "invoice.jpg", ask="Read this document.")
    image = next(b for b in blocks if b["type"] == "image")
    assert image["source"]["media_type"] == "image/jpeg"  # type: ignore[typeddict-item]
    assert base64.b64decode(image["source"]["data"]) == data  # type: ignore[typeddict-item]


def screenshot(width: int, height: int, *, noise: bool = False) -> bytes:
    image = (
        Image.effect_noise((width, height), 100) if noise else Image.new("L", (width, height), 255)
    )
    out = io.BytesIO()
    image.convert("RGBA").save(out, "PNG")
    return out.getvalue()


def test_a_screenshot_stays_a_png() -> None:
    data = screenshot(3000, 1800)
    out = image_for_claude(data)
    assert media_type(out) == "image/png"
    assert max(Image.open(io.BytesIO(out)).size) <= MAX_EDGE
    blocks = content_blocks("image", out, "pi.png", ask="Read this document.")
    image = next(b for b in blocks if b["type"] == "image")
    assert image["source"]["media_type"] == "image/png"  # type: ignore[typeddict-item]


def test_a_png_too_large_once_shrunk_becomes_a_jpeg() -> None:
    out = image_for_claude(screenshot(3000, 3000, noise=True))
    assert media_type(out) == "image/jpeg" and len(out) <= MAX_BYTES


def test_another_image_format_is_refused() -> None:
    out = io.BytesIO()
    Image.new("RGB", (10, 10)).save(out, "GIF")
    with pytest.raises(ValueError, match="not a JPEG or PNG"):
        image_for_claude(out.getvalue())
