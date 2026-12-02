"""Read-only Google Drive access for the SERP data folder.

The Drive folder is the same one the team already fills by hand. Nothing here
writes to Drive, mints links, or stores a browser session: the backend uses the
existing server-side Google credential (service account or OAuth refresh
token) and asks Drive for the files inside one configured folder.

Google-native files (Docs, Sheets) are exported to a plain format at download
time so the importer always sees bytes it can parse. Binary uploads are read
as-is.
"""

from __future__ import annotations

import io
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass

from googleapiclient.discovery import Resource, build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload

from app.config import get_settings
from app.services.google_credentials import GoogleCredentialError, load_google_credentials

DRIVE_SCOPES = ("https://www.googleapis.com/auth/drive.readonly",)

FOLDER_MIME = "application/vnd.google-apps.folder"
GOOGLE_DOC_MIME = "application/vnd.google-apps.document"
GOOGLE_SHEET_MIME = "application/vnd.google-apps.spreadsheet"
GOOGLE_SLIDES_MIME = "application/vnd.google-apps.presentation"

# Google-native files have no bytes of their own; export them to the format the
# importer understands. Anything else is downloaded untouched.
EXPORT_FORMATS: dict[str, tuple[str, str]] = {
    GOOGLE_DOC_MIME: ("text/markdown", ".md"),
    GOOGLE_SHEET_MIME: ("text/csv", ".csv"),
}


class DriveError(RuntimeError):
    """A Drive request could not be completed (credentials, scope or API)."""


@dataclass(frozen=True)
class DriveFile:
    """One Drive item, with the folder path it was found under."""

    id: str
    name: str
    mime_type: str
    size: int | None
    modified_time: str | None
    folder: str
    path: str

    @property
    def is_google_native(self) -> bool:
        return self.mime_type.startswith("application/vnd.google-apps.")

    @property
    def export_name(self) -> str:
        if self.mime_type == GOOGLE_DOC_MIME:
            return f"{self.name}.md"
        if self.mime_type == GOOGLE_SHEET_MIME:
            return f"{self.name}.csv"
        if self.mime_type == GOOGLE_SLIDES_MIME:
            return f"{self.name}.pptx"
        return self.name


def _client(credentials_path: str | None = None) -> Resource:
    settings = get_settings()
    path = credentials_path or settings.serp_credentials_path
    if not path:
        raise DriveError(
            "No Google credential is configured. Set SERP_CREDENTIALS_FILE or "
            "GOOGLE_APPLICATION_CREDENTIALS."
        )
    try:
        credentials = load_google_credentials(
            path,
            DRIVE_SCOPES,
            token_path=os.environ.get("GOOGLE_OAUTH_TOKEN_FILE") or None,
        )
    except GoogleCredentialError as exc:
        raise DriveError(str(exc)) from exc
    try:
        return build("drive", "v3", credentials=credentials, cache_discovery=False)
    except Exception as exc:  # pragma: no cover - construction rarely fails
        raise DriveError(f"Could not initialise the Drive client: {exc}") from exc


class DriveClient:
    """Thin, read-only wrapper over Drive ``files.list`` / ``files.get``."""

    def __init__(self, folder_id: str | None = None, credentials_path: str | None = None):
        settings = get_settings()
        self.folder_id = folder_id or settings.serp_drive_folder_id
        self._credentials_path = credentials_path
        self._service = _client(credentials_path)
        # Listings fan out across a folder tree; each worker gets its own
        # transport because the Google HTTP client is not thread-safe.
        self._thread_local = threading.local()
        self._thread_local.service = self._service

    def _service_for_thread(self) -> Resource:
        service = getattr(self._thread_local, "service", None)
        if service is None:
            service = _client(self._credentials_path)
            self._thread_local.service = service
        return service

    def _call(self, label: str, request):
        try:
            return request.execute()
        except HttpError as exc:
            status = getattr(exc.resp, "status", None)
            if status == 403:
                raise DriveError(
                    "Drive refused the request (403). The Google credential needs the "
                    "drive.readonly scope and access to the folder."
                ) from exc
            if status == 404:
                raise DriveError(f"Drive folder or file not found ({label}).") from exc
            raise DriveError(f"Drive request failed ({label}): {exc}") from exc

    def folder_name(self) -> str:
        if not self.folder_id:
            raise DriveError("No Drive folder id is configured (SERP_DRIVE_FOLDER_ID).")
        payload = self._call(
            "folder metadata",
            self._service.files().get(
                fileId=self.folder_id,
                fields="id,name,mimeType",
                supportsAllDrives=True,
            ),
        )
        return (payload.get("name") or self.folder_id).strip()

    def _list_children(self, folder_id: str) -> list[dict]:
        items: list[dict] = []
        page_token = None
        while True:
            payload = self._call(
                f"list {folder_id}",
                self._service_for_thread().files().list(
                    q=f"'{folder_id}' in parents and trashed = false",
                    fields=(
                        "nextPageToken,"
                        "files(id,name,mimeType,size,modifiedTime,shortcutDetails)"
                    ),
                    orderBy="name_natural",
                    pageSize=1000,
                    pageToken=page_token,
                    supportsAllDrives=True,
                    includeItemsFromAllDrives=True,
                ),
            )
            items.extend(payload.get("files", []))
            page_token = payload.get("nextPageToken")
            if not page_token:
                break
        return items

    def list_folder(self, folder_id: str | None = None, *, recursive: bool = True) -> list[DriveFile]:
        """List every non-trashed item below ``folder_id`` in stable name order.

        Sibling folders are listed concurrently: the research folder holds one
        folder per keyword run, and a serial walk would make the report wait on
        dozens of round-trips.
        """
        root = folder_id or self.folder_id
        if not root:
            raise DriveError("No Drive folder id is configured (SERP_DRIVE_FOLDER_ID).")

        found: list[DriveFile] = []
        pending: list[tuple[str, str]] = [(root, "")]
        seen: set[str] = set()
        while pending:
            level = [(current, prefix) for current, prefix in pending if current not in seen]
            pending = []
            for current, _ in level:
                seen.add(current)
            if not level:
                break
            if len(level) > 1:
                with ThreadPoolExecutor(max_workers=min(8, len(level))) as pool:
                    listings = list(
                        pool.map(lambda entry: (entry, self._list_children(entry[0])), level)
                    )
            else:
                listings = [(entry, self._list_children(entry[0])) for entry in level]

            for (_, prefix), items in listings:
                for item in items:
                    mime_type = item.get("mimeType") or ""
                    name = item.get("name") or item.get("id") or "untitled"
                    path = f"{prefix}{name}"
                    if mime_type == FOLDER_MIME:
                        if recursive:
                            pending.append((item["id"], f"{path}/"))
                        continue
                    found.append(
                        DriveFile(
                            id=item["id"],
                            name=name,
                            mime_type=mime_type,
                            size=int(item["size"]) if str(item.get("size", "")).isdigit() else None,
                            modified_time=item.get("modifiedTime"),
                            folder=prefix.rstrip("/"),
                            path=path,
                        )
                    )
        return sorted(found, key=lambda f: f.path.lower())

    def download(self, file: DriveFile) -> tuple[bytes, str]:
        """Return ``(bytes, filename)`` for one item, exporting Google-native files."""
        if file.mime_type == GOOGLE_SHEET_MIME:
            # CSV export covers the first sheet only; the importer asks the user
            # for one sheet per file, so this is the intended export.
            data = self._call(
                f"export {file.path}",
                self._service.files().export_media(fileId=file.id, mimeType="text/csv"),
            )
            return data, file.export_name
        if file.mime_type == GOOGLE_DOC_MIME:
            data = self._call(
                f"export {file.path}",
                self._service.files().export_media(fileId=file.id, mimeType="text/markdown"),
            )
            return data, file.export_name
        request = self._service.files().get_media(fileId=file.id, supportsAllDrives=True)
        buffer = io.BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return buffer.getvalue(), file.name
