"""Sorting a folder of photos into SKU folders, with a fake Drive."""

from __future__ import annotations

import io
from typing import Any

import pytest
from PIL import Image

from mansa_agents.claude.photos import PhotoMatch
from mansa_agents.files.images import PHOTO_EDGE, optimise_photo
from mansa_agents.google_drive import FOLDER, NoStorageError, folder_id_from
from mansa_agents.purchasing import photo_sort
from mansa_agents.purchasing.photo_sort import Product, SortItem, by_name


def jpeg(size: tuple[int, int] = (40, 30), gps: bool = False) -> bytes:
    image = Image.new("RGB", size, "brown")
    out = io.BytesIO()
    exif = Image.Exif()
    if gps:
        exif[0x8825] = {2: (9.0, 0.0, 0.0)}  # GPSInfo
    image.save(out, "JPEG", exif=exif)
    return out.getvalue()


class FakeDrive:
    def __init__(self, *, storage: bool = True) -> None:
        self.files: dict[str, dict[str, Any]] = {}
        self.data: dict[str, bytes] = {}
        self.storage = storage
        self._next = 0
        self.account = "pablo@example.iam.gserviceaccount.com"

    def add(self, name: str, parent: str, mime: str = "image/jpeg", data: bytes = b"") -> str:
        self._next += 1
        fid = f"f{self._next}"
        self.files[fid] = {"id": fid, "name": name, "mimeType": mime, "parent": parent}
        self.data[fid] = data
        return fid

    async def children(self, parent: str, *, folders: bool | None = None) -> list[dict[str, Any]]:
        out = [f for f in self.files.values() if f["parent"] == parent]
        if folders is True:
            out = [f for f in out if f["mimeType"] == FOLDER]
        elif folders is False:
            out = [f for f in out if f["mimeType"] != FOLDER]
        return sorted(out, key=lambda f: f["name"])

    async def folder(self, name: str, parent: str) -> str:
        for f in await self.children(parent, folders=True):
            if f["name"] == name:
                return str(f["id"])
        return self.add(name, parent, FOLDER)

    async def download(self, file_id: str) -> bytes:
        return self.data[file_id]

    async def move(self, file_id: str, to: str, *, name: str | None = None) -> None:
        self.files[file_id]["parent"] = to

    async def upload(self, name: str, parent: str, data: bytes, mime_type: str) -> str:
        if not self.storage:
            raise NoStorageError("no storage")
        return self.add(name, parent, mime_type, data)

    def path(self, file_id: str) -> str:
        parts = []
        while file_id in self.files:
            parts.append(self.files[file_id]["name"])
            file_id = self.files[file_id]["parent"]
        return "/".join(reversed(parts))


PRODUCTS = [
    Product("sofa-cabo-oak-trsse-wh", "MS-2301 F3", "Cabo sofa · oak · Tresse white"),
    Product("sofa-cabo-oak-trsse-wh-wide", "MS-2302 F3", "Cabo wide sofa · oak · Tresse white"),
    Product("lchr-shibuya-ylw", "CH-118", "Shibuya lounge chair · yellow leather"),
]


def test_names_give_the_sku_or_the_supplier_code() -> None:
    assert (
        by_name("sofa-cabo-oak-trsse-wh-wide_front.jpg", PRODUCTS) == "sofa-cabo-oak-trsse-wh-wide"
    )
    assert by_name("SOFA CABO OAK TRSSE WH 2.png", PRODUCTS) == "sofa-cabo-oak-trsse-wh"
    assert by_name("ch118 side.jpg", PRODUCTS) == "lchr-shibuya-ylw"
    assert by_name("MS-2302F3.jpg", PRODUCTS) == "sofa-cabo-oak-trsse-wh-wide"
    assert by_name("IMG_0012.JPG", PRODUCTS) is None


def test_drive_folder_links() -> None:
    fid = "1AbCdEfGhIjKlMnOpQrStUvWxYz012345"
    assert folder_id_from(f"here: https://drive.google.com/drive/folders/{fid}?usp=sharing") == fid
    assert folder_id_from(f"https://drive.google.com/drive/u/1/folders/{fid}") == fid
    assert folder_id_from("no link here") is None


def test_optimised_photos_are_upright_smaller_jpegs_without_location() -> None:
    out = optimise_photo(jpeg((5000, 3000), gps=True))
    image = Image.open(io.BytesIO(out))
    assert image.format == "JPEG" and max(image.size) == PHOTO_EDGE
    assert 0x8825 not in image.getexif()


async def test_photos_are_named_then_filed_with_an_optimised_copy(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    drive = FakeDrive()
    inbox = drive.add("Cabo photos", "root", FOLDER)
    drive.add("sofa-cabo-oak-trsse-wh-wide_1.jpg", inbox, data=jpeg())
    sub = drive.add("CH-118", inbox, FOLDER)
    drive.add("IMG_1.jpg", sub, data=jpeg())
    drive.add("IMG_0012.JPG", inbox, data=jpeg())
    drive.add("IMG_0013.JPG", inbox, data=jpeg())
    drive.add("notes.txt", inbox, "text/plain")

    async def match(
        client: Any, *, model: str, products: list[str], photos: list[Any]
    ) -> list[PhotoMatch]:
        assert [label for label, _ in photos] == ["photo 1", "photo 2"]
        return [
            PhotoMatch(photo="photo 1", sku="sofa-cabo-oak-trsse-wh", reason="three seats, white"),
            PhotoMatch(photo="photo 2", sku=None, reason="a carton label"),
        ]

    monkeypatch.setattr(photo_sort, "match_photos", match)
    items = await photo_sort.propose(drive, None, "test", inbox, PRODUCTS)  # type: ignore[arg-type]
    assert [(i.name, i.sku, i.how) for i in items] == [
        ("CH-118/IMG_1.jpg", "lchr-shibuya-ylw", "folder name"),
        ("IMG_0012.JPG", "sofa-cabo-oak-trsse-wh", "three seats, white"),
        ("sofa-cabo-oak-trsse-wh-wide_1.jpg", "sofa-cabo-oak-trsse-wh-wide", "file name"),
        ("IMG_0013.JPG", None, "a carton label"),
    ]

    supplier = drive.add("S4", "products", FOLDER)
    filed = await photo_sort.file_photos(drive, supplier, items)
    assert filed.skus == {
        "lchr-shibuya-ylw": 1,
        "sofa-cabo-oak-trsse-wh": 1,
        "sofa-cabo-oak-trsse-wh-wide": 1,
    }
    assert filed.optimised == 3 and filed.problems == []
    paths = sorted(drive.path(f) for f, v in drive.files.items() if v["mimeType"] != FOLDER)
    assert "S4/lchr-shibuya-ylw/og-photos/IMG_1.jpg" in paths
    assert "S4/lchr-shibuya-ylw/photos/lchr-shibuya-ylw-01.jpg" in paths
    assert "Cabo photos/IMG_0013.JPG" in paths  # the one it couldn't place stays put


async def test_without_storage_the_originals_are_still_filed() -> None:
    drive = FakeDrive(storage=False)
    inbox = drive.add("in", "root", FOLDER)
    a = drive.add("a.jpg", inbox, data=jpeg())
    b = drive.add("b.jpg", inbox, data=jpeg())
    supplier = drive.add("S4", "products", FOLDER)
    items = [
        SortItem(a, "a.jpg", "lchr-shibuya-ylw", "file name"),
        SortItem(b, "b.jpg", "lchr-shibuya-ylw", "file name"),
    ]
    filed = await photo_sort.file_photos(drive, supplier, items)  # type: ignore[arg-type]
    assert filed.skus == {"lchr-shibuya-ylw": 2} and filed.optimised == 0
    assert filed.problems == ["no storage"]  # said once, not per photo
    assert drive.path(a) == "S4/lchr-shibuya-ylw/og-photos/a.jpg"
