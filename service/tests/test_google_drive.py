"""Finding a SKU's first photo in the asset pipeline's Drive layout."""

from __future__ import annotations

from typing import Any

from mansa_agents.google_drive import FOLDER, ProductPhotos


class FakeDrive:
    """products/S4/<sku>/{photos,og-photos}/ with a few files."""

    def __init__(self) -> None:
        self.tree: dict[str, list[dict[str, Any]]] = {
            "products": [_folder("s4", "S4"), _folder("s5", "S5")],
            "s4": [_folder("chair", "dchr-heritage-oak-red-ppr-cord"), _folder("bare", "otto-x")],
            "chair": [_folder("og", "og-photos"), _folder("photos", "photos")],
            "og": [_file("orig", "a original.jpg")],
            "photos": [
                _file("notes", "a notes.txt", "text/plain"),
                _file("front", "b front.jpg"),
                _file("side", "c side.jpg"),
            ],
            "bare": [],
        }
        self.listed: list[str] = []
        self.shared = True
        self.account = "pablo@example.iam.gserviceaccount.com"

    async def can_open(self, file_id: str) -> bool:
        return self.shared

    async def children(
        self, folder_id: str, *, folders: bool | None = None
    ) -> list[dict[str, Any]]:
        self.listed.append(folder_id)
        items = self.tree.get(folder_id, [])
        if folders is None:
            return items
        return [i for i in items if (i["mimeType"] == FOLDER) == folders]

    async def download(self, file_id: str) -> bytes:
        return file_id.encode()


def _folder(id_: str, name: str) -> dict[str, Any]:
    return {"id": id_, "name": name, "mimeType": FOLDER}


def _file(id_: str, name: str, mime: str = "image/jpeg") -> dict[str, Any]:
    return {"id": id_, "name": name, "mimeType": mime, "size": "1000"}


async def test_first_photo_in_the_photos_folder() -> None:
    drive = FakeDrive()
    photos = ProductPhotos(drive, "products")  # type: ignore[arg-type]
    found = await photos.first_photos("S4", ["dchr-heritage-oak-red-ppr-cord", "otto-x", "nope"])

    chair = found["dchr-heritage-oak-red-ppr-cord"]
    assert chair is not None and chair.file_id == "front"  # not the text file, not og-photos
    assert chair.folder == "products/S4/dchr-heritage-oak-red-ppr-cord/photos"
    assert found["otto-x"] == "no photos folder in products/S4/otto-x"
    assert found["nope"] == "no folder named nope in products/S4"
    assert drive.listed.count("products") == 1 and drive.listed.count("s4") == 1
    assert await photos.download(chair) == b"front"


async def test_unknown_supplier_has_no_photos() -> None:
    photos = ProductPhotos(FakeDrive(), "products")  # type: ignore[arg-type]
    assert await photos.first_photo("S9", "dchr-heritage-oak-red-ppr-cord") == (
        "no S9 folder in products"
    )


async def test_a_folder_not_shared_with_pablo_is_said_once() -> None:
    import pytest

    from mansa_agents.google_drive import DriveError

    drive = FakeDrive()
    drive.shared = False
    photos = ProductPhotos(drive, "products")  # type: ignore[arg-type]
    with pytest.raises(DriveError, match="not shared with Pablo's Google account"):
        await photos.first_photos("S4", ["dchr-heritage-oak-red-ppr-cord"])
