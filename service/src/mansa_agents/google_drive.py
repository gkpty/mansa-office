"""Product photos from Google Drive, read through the service account.

The layout is the asset pipeline's: ``products/<supplier>/<sku>/photos/``, where
``photos`` holds the finished photos (the pipeline keeps originals in ``og-photos``).
The products folder must be shared with the service account, and the Drive API
must be enabled in the service account's Google Cloud project. Viewer is enough
to read photos; sorting a folder of photos into SKU folders (photo_sort.py)
needs Editor on the products folder and on the folder the photos come in.

A service account has no Drive storage of its own, so the optimised copies it
uploads need either a products folder in a shared drive, or
GOOGLE_DRIVE_IMPERSONATE: a user Pablo acts as, through domain-wide delegation,
who then owns the files. Folders and moves need neither.
"""

from __future__ import annotations

import asyncio
import json
import re
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

import google.auth.transport.requests
import httpx
from google.oauth2 import service_account

SCOPES = ["https://www.googleapis.com/auth/drive"]
API = "https://www.googleapis.com/drive/v3/files"
UPLOAD_API = "https://www.googleapis.com/upload/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"
PHOTOS_SUBDIR = "photos"
ORIGINALS_SUBDIR = "og-photos"
# Odoo resizes what it gets; anything bigger than this is not a product photo.
MAX_PHOTO_BYTES = 20 * 1024 * 1024


@dataclass(frozen=True)
class Photo:
    file_id: str
    name: str
    mime_type: str
    folder: str  # where it was found, for messages: "products/S4/<sku>/photos"


class DriveError(RuntimeError):
    pass


class NoStorageError(DriveError):
    """Drive refused a new file: the service account owns it and has no storage."""


def folder_id_from(text: str) -> str | None:
    """The folder id in a Drive link such as https://drive.google.com/drive/folders/<id>."""

    m = re.search(r"drive\.google\.com/(?:drive/(?:u/\d+/)?folders/|open\?id=)([\w-]{20,})", text)
    return m.group(1) if m else None


class DriveClient:
    def __init__(
        self,
        key_file: str,
        *,
        subject: str = "",
        transport: httpx.AsyncBaseTransport | None = None,
    ) -> None:
        credentials = service_account.Credentials.from_service_account_file(  # type: ignore[no-untyped-call]
            key_file, scopes=SCOPES
        )
        self._credentials = credentials.with_subject(subject) if subject else credentials
        self._http = httpx.AsyncClient(timeout=60.0, transport=transport)

    async def aclose(self) -> None:
        await self._http.aclose()

    async def __aenter__(self) -> DriveClient:
        return self

    async def __aexit__(self, *exc: object) -> None:
        await self.aclose()

    async def _headers(self) -> dict[str, str]:
        if not self._credentials.valid:
            await asyncio.to_thread(
                self._credentials.refresh, google.auth.transport.requests.Request()
            )
        return {"Authorization": f"Bearer {self._credentials.token}"}

    async def children(
        self, folder_id: str, *, folders: bool | None = None
    ) -> list[dict[str, Any]]:
        """A folder's children sorted by name; only folders, only files, or both."""
        q = f"'{folder_id}' in parents and trashed = false"
        if folders is True:
            q += f" and mimeType = '{FOLDER}'"
        elif folders is False:
            q += f" and mimeType != '{FOLDER}'"
        found: list[dict[str, Any]] = []
        token: str | None = None
        while True:
            params: dict[str, Any] = {
                "q": q,
                "fields": "nextPageToken, files(id, name, mimeType, size)",
                "orderBy": "name",
                "pageSize": 1000,
                "supportsAllDrives": "true",
                "includeItemsFromAllDrives": "true",
            }
            if token:
                params["pageToken"] = token
            response = await self._http.get(API, params=params, headers=await self._headers())
            _raise_for(response)
            body = response.json()
            found.extend(body.get("files", []))
            token = body.get("nextPageToken")
            if not token:
                return found

    @property
    def account(self) -> str:
        """The service account's email: what folders must be shared with."""
        return str(self._credentials.service_account_email)

    async def can_open(self, file_id: str) -> bool:
        """False when Drive does not show the file to us: not shared, or gone."""
        response = await self._http.get(
            f"{API}/{file_id}",
            params={"fields": "id", "supportsAllDrives": "true"},
            headers=await self._headers(),
        )
        if response.status_code == 404:
            return False
        _raise_for(response)
        return True

    async def download(self, file_id: str) -> bytes:
        response = await self._http.get(
            f"{API}/{file_id}",
            params={"alt": "media", "supportsAllDrives": "true"},
            headers=await self._headers(),
        )
        _raise_for(response)
        return response.content

    async def create_folder(self, name: str, parent: str) -> str:
        response = await self._http.post(
            API,
            params={"supportsAllDrives": "true", "fields": "id"},
            json={"name": name, "mimeType": FOLDER, "parents": [parent]},
            headers=await self._headers(),
        )
        _raise_for(response)
        return str(response.json()["id"])

    async def folder(self, name: str, parent: str) -> str:
        """The child folder with this name, made if it isn't there."""
        for f in await self.children(parent, folders=True):
            if f["name"].strip() == name:
                return str(f["id"])
        return await self.create_folder(name, parent)

    async def move(self, file_id: str, to: str, *, name: str | None = None) -> None:
        """Move a file into a folder, out of all its current ones. The owner stays the same."""
        response = await self._http.get(
            f"{API}/{file_id}",
            params={"fields": "parents", "supportsAllDrives": "true"},
            headers=await self._headers(),
        )
        _raise_for(response)
        params = {
            "addParents": to,
            "removeParents": ",".join(response.json().get("parents", [])),
            "supportsAllDrives": "true",
            "fields": "id",
        }
        response = await self._http.patch(
            f"{API}/{file_id}",
            params=params,
            json={"name": name} if name else {},
            headers=await self._headers(),
        )
        _raise_for(response)

    async def upload(self, name: str, parent: str, data: bytes, mime_type: str) -> str:
        boundary = "pablo-upload-boundary"
        metadata = json.dumps({"name": name, "parents": [parent]})
        body = (
            (
                f"--{boundary}\r\nContent-Type: application/json; charset=UTF-8\r\n\r\n"
                f"{metadata}\r\n--{boundary}\r\nContent-Type: {mime_type}\r\n\r\n"
            ).encode()
            + data
            + f"\r\n--{boundary}--\r\n".encode()
        )
        response = await self._http.post(
            UPLOAD_API,
            params={"uploadType": "multipart", "supportsAllDrives": "true", "fields": "id"},
            content=body,
            headers={
                **await self._headers(),
                "Content-Type": f"multipart/related; boundary={boundary}",
            },
        )
        if response.status_code == 403 and "storage" in response.text.lower():
            raise NoStorageError(
                "Google Drive won't store files Pablo makes: his service account has no "
                "storage. Move the products folder into a shared drive, or set "
                "GOOGLE_DRIVE_IMPERSONATE to a user he can act as."
            )
        _raise_for(response)
        return str(response.json()["id"])


def _raise_for(response: httpx.Response) -> None:
    if response.is_success:
        return
    try:
        reason = response.json()["error"]["message"]
    except (ValueError, KeyError, TypeError):
        reason = response.text[:200]
    raise DriveError(f"Google Drive answered {response.status_code}: {reason}")


class ProductPhotos:
    """Finds a SKU's first photo under the products folder.

    A SKU without a photo gets the reason instead, as text, so Gabriel knows
    what to fix in Drive. A products folder the service account cannot open
    raises DriveError: every SKU would look photo-less, which is misleading.
    """

    def __init__(self, drive: DriveClient, products_folder_id: str) -> None:
        self._drive = drive
        self._root = products_folder_id
        self.root = products_folder_id
        self._suppliers: dict[str, str] | None = None
        self._skus: dict[str, dict[str, str]] = {}

    async def _check_root(self) -> None:
        if not await self._drive.can_open(self._root):
            raise DriveError(
                "the products folder is not shared with Pablo's Google account "
                f"({self._drive.account}). Share it as Viewer and ask again."
            )

    async def _supplier_folder(self, supplier: str) -> str | None:
        if self._suppliers is None:
            await self._check_root()
            self._suppliers = {
                f["name"].strip().lower(): f["id"]
                for f in await self._drive.children(self._root, folders=True)
            }
        return self._suppliers.get(supplier.strip().lower())

    async def first_photo(self, supplier: str, sku: str) -> Photo | str:
        supplier_id = await self._supplier_folder(supplier)
        if supplier_id is None:
            return f"no {supplier} folder in products"
        if supplier_id not in self._skus:
            self._skus[supplier_id] = {
                f["name"].strip(): f["id"]
                for f in await self._drive.children(supplier_id, folders=True)
            }
        sku_id = self._skus[supplier_id].get(sku)
        if sku_id is None:
            return f"no folder named {sku} in products/{supplier}"
        subdirs = {f["name"]: f["id"] for f in await self._drive.children(sku_id, folders=True)}
        files: list[dict[str, Any]] = []
        # The finished photos first; the originals when nobody made finished ones.
        for subdir in (PHOTOS_SUBDIR, ORIGINALS_SUBDIR):
            if (folder_id := subdirs.get(subdir)) is None:
                continue
            where = f"products/{supplier}/{sku}/{subdir}"
            files = await self._drive.children(folder_id, folders=False)
            for f in files:
                if (
                    f.get("mimeType", "").startswith("image/")
                    and int(f.get("size") or 0) <= MAX_PHOTO_BYTES
                ):
                    return Photo(f["id"], f["name"], f["mimeType"], where)
        if not subdirs.keys() & {PHOTOS_SUBDIR, ORIGINALS_SUBDIR}:
            return f"no {PHOTOS_SUBDIR} folder in products/{supplier}/{sku}"
        where = f"products/{supplier}/{sku}/{PHOTOS_SUBDIR}"
        return f"no image in {where}" + (f" ({len(files)} other file(s))" if files else "")

    async def first_photos(self, supplier: str, skus: Iterable[str]) -> dict[str, Photo | str]:
        found: dict[str, Photo | str] = {}
        for sku in skus:  # in turn: the supplier's folder list is read once and reused
            found[sku] = await self.first_photo(supplier, sku)
        return found

    async def download(self, photo: Photo) -> bytes:
        return await self._drive.download(photo.file_id)

    @property
    def drive(self) -> DriveClient:
        return self._drive

    async def supplier_folder(self, supplier: str) -> str | None:
        return await self._supplier_folder(supplier)
