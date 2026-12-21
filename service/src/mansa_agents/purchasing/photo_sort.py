"""Sort a folder of product photos into the products folder's SKU folders.

Gabriel shares a Drive folder with the order's photos, in any order and with any
names. Pablo:

1. lists its photos (and those one folder down: a subfolder named after a SKU
   or a supplier code gives its photos that product);
2. names each photo's product: from its file or folder name when that holds a
   SKU or the supplier's code, otherwise Claude looks at it (claude/photos.py);
3. shows the list; Gabriel unticks any he disagrees with;
4. files the ticked ones: products/<supplier>/<sku>/og-photos gets the original
   (moved, so its owner stays the same) and products/<supplier>/<sku>/photos an
   optimised copy named <sku>-01.jpg, -02… (files/images.optimise_photo).

Then the Odoo plan picks the first photo of each SKU up as the product's photo.
"""

from __future__ import annotations

import asyncio
import re
from dataclasses import asdict, dataclass
from typing import Any

import anthropic

from ..claude.photos import match_photos
from ..files.images import optimise_photo, thumbnail
from ..google_drive import (
    ORIGINALS_SUBDIR,
    PHOTOS_SUBDIR,
    DriveClient,
    DriveError,
    NoStorageError,
)
from .sheet_check import SheetRow

IMAGE_TYPES = ("image/jpeg", "image/png")
MAX_PHOTOS = 200


@dataclass
class Product:
    sku: str
    code: str  # the supplier's code, "" when there is none
    text: str  # what Claude reads to tell it apart

    @classmethod
    def from_row(cls, row: SheetRow) -> Product:
        bits = [row.get(c) for c in ("Name", "finish", "fabric name", "upholstery", "color")]
        return cls(row.sku, row.get("supplier ref"), " · ".join(b for b in bits if b))


@dataclass
class SortItem:
    file_id: str
    name: str  # as it is in Drive, with its subfolder: "sofa-a/IMG_0012.jpg"
    sku: str | None
    how: str  # "file name", "folder name", or what Claude saw


def _key(text: str) -> str:
    return re.sub(r"[^a-z0-9]", "", text.lower())


def by_name(name: str, products: list[Product]) -> str | None:
    """The SKU a file or folder name gives, when exactly one product fits."""
    key = _key(name)
    hits = {p.sku for p in products if _key(p.sku) and _key(p.sku) in key}
    if len(hits) > 1:  # "sofa-a" inside "sofa-a-wide": the longest SKU named wins
        longest = max(hits, key=len)
        hits = {longest} if all(_key(h) in _key(longest) for h in hits) else hits
    if len(hits) == 1:
        return hits.pop()
    if hits:
        return None
    coded = [p for p in products if len(_key(p.code)) >= 4 and _key(p.code) in key]
    size = max((len(_key(p.code)) for p in coded), default=0)
    best = {p.sku for p in coded if len(_key(p.code)) == size}
    return best.pop() if len(best) == 1 else None


async def list_photos(drive: DriveClient, folder_id: str) -> list[tuple[str, str, str]]:
    """(file id, name with its subfolder, folder name) for each JPEG or PNG."""
    out: list[tuple[str, str, str]] = []
    for f in await drive.children(folder_id):
        if f.get("mimeType") in IMAGE_TYPES:
            out.append((f["id"], f["name"], ""))
        elif f.get("mimeType", "").endswith(".folder"):
            for g in await drive.children(f["id"], folders=False):
                if g.get("mimeType") in IMAGE_TYPES:
                    out.append((g["id"], f"{f['name']}/{g['name']}", f["name"]))
    return out[:MAX_PHOTOS]


async def propose(
    drive: DriveClient,
    claude: anthropic.AsyncAnthropic,
    model: str,
    folder_id: str,
    products: list[Product],
) -> list[SortItem]:
    photos = await list_photos(drive, folder_id)
    items: list[SortItem] = []
    unknown: list[tuple[str, str]] = []
    for file_id, name, folder in photos:
        if sku := by_name(name.rsplit("/", 1)[-1], products):
            items.append(SortItem(file_id, name, sku, "file name"))
        elif folder and (sku := by_name(folder, products)):
            items.append(SortItem(file_id, name, sku, "folder name"))
        else:
            unknown.append((file_id, name))
    if unknown:
        thumbs = await asyncio.gather(*(drive.download(fid) for fid, _ in unknown))
        labelled = []
        for i, data in enumerate(thumbs):
            try:
                labelled.append((f"photo {i + 1}", thumbnail(data)))
            except ValueError:
                continue
        matches = await match_photos(
            claude,
            model=model,
            products=[f"{p.sku}: {p.text}" for p in products],
            photos=labelled,
        )
        said = {m.photo: m for m in matches}
        skus = {p.sku for p in products}
        for i, (file_id, name) in enumerate(unknown):
            m = said.get(f"photo {i + 1}")
            sku = m.sku if m and m.sku in skus else None
            items.append(SortItem(file_id, name, sku, m.reason if m else "couldn't open it"))
    return sorted(items, key=lambda it: (it.sku is None, it.sku or "", it.name))


def sort_card(items: list[SortItem]) -> dict[str, Any]:
    return {
        "type": "photo_sort",
        "open": True,
        "items": [asdict(i) for i in items],
    }


@dataclass
class Filed:
    skus: dict[str, int]  # photos filed per SKU
    optimised: int
    problems: list[str]


async def file_photos(drive: DriveClient, supplier_folder: str, items: list[SortItem]) -> Filed:
    """Move each original into <sku>/og-photos and put an optimised copy in <sku>/photos."""
    filed: dict[str, int] = {}
    problems: list[str] = []
    optimised = 0
    can_upload = True
    folders: dict[str, tuple[str, str]] = {}
    for item in items:
        if item.sku is None:
            continue
        try:
            if item.sku not in folders:
                sku_folder = await drive.folder(item.sku, supplier_folder)
                folders[item.sku] = (
                    await drive.folder(ORIGINALS_SUBDIR, sku_folder),
                    await drive.folder(PHOTOS_SUBDIR, sku_folder),
                )
            originals, finished = folders[item.sku]
            data = await drive.download(item.file_id) if can_upload else b""
            await drive.move(item.file_id, originals)
            filed[item.sku] = filed.get(item.sku, 0) + 1
            if can_upload:
                taken = len(await drive.children(finished, folders=False))
                try:
                    await drive.upload(
                        f"{item.sku}-{taken + 1:02d}.jpg",
                        finished,
                        optimise_photo(data),
                        "image/jpeg",
                    )
                    optimised += 1
                except NoStorageError as e:
                    can_upload = False
                    problems.append(str(e))
                except ValueError as e:
                    problems.append(f"{item.name}: {e}")
        except DriveError as e:
            problems.append(f"{item.name}: {e}")
    return Filed(filed, optimised, problems)
