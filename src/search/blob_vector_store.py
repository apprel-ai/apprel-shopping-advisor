from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any
from uuid import uuid4

from azure.storage.blob import BlobServiceClient
from azure.core.exceptions import ResourceExistsError

from src.core.config import settings


@dataclass(slots=True)
class BlobSnapshotPointer:
    container_name: str
    blob_name: str
    blob_url: str
    size_bytes: int
    sha256: str
    etag: str | None = None
    credential: dict[str, Any] | None = None

    def to_metadata(self) -> dict[str, Any]:
        metadata: dict[str, Any] = {
            "provider": "azure_blob",
            "container_name": self.container_name,
            "blob_name": self.blob_name,
            "blob_url": self.blob_url,
            "size_bytes": int(self.size_bytes),
            "sha256": self.sha256,
        }
        if self.etag:
            metadata["etag"] = self.etag
        if self.credential:
            metadata["credential"] = self.credential
        return metadata


class AzureBlobVectorStoreClient:
    def __init__(self) -> None:
        self._settings = settings

    def download_payload_from_pointer(
        self,
        pointer: BlobSnapshotPointer,
    ) -> bytes:
        connection_string = _extract_connection_string(pointer.credential)
        if not connection_string:
            connection_string = self._settings.vector_store_blob_connection_string.get_secret_value().strip()
        if not connection_string:
            raise ValueError("No connection string found in snapshot metadata or settings")

        client = BlobServiceClient.from_connection_string(connection_string)
        blob_client = client.get_blob_client(
            container=pointer.container_name,
            blob=pointer.blob_name,
        )
        payload = blob_client.download_blob().readall()
        if not isinstance(payload, (bytes, bytearray)):
            raise ValueError("Downloaded vector snapshot payload is invalid")
        payload_bytes = bytes(payload)
        checksum = hashlib.sha256(payload_bytes).hexdigest()
        if pointer.sha256 and checksum != pointer.sha256:
            raise ValueError("Downloaded vector snapshot checksum mismatch")
        return payload_bytes


def parse_blob_pointer(snapshot_metadata: dict[str, Any] | None) -> BlobSnapshotPointer | None:
    if not isinstance(snapshot_metadata, dict):
        return None
    raw = snapshot_metadata.get("blob_payload")
    if not isinstance(raw, dict):
        return None

    container_name = _as_str(raw.get("container_name"))
    blob_name = _as_str(raw.get("blob_name"))
    blob_url = _as_str(raw.get("blob_url"))
    sha256 = _as_str(raw.get("sha256"))
    if not container_name or not blob_name or not blob_url or not sha256:
        return None

    size_bytes = _as_int(raw.get("size_bytes")) or 0
    credential = raw.get("credential") if isinstance(raw.get("credential"), dict) else None

    return BlobSnapshotPointer(
        container_name=container_name,
        blob_name=blob_name,
        blob_url=blob_url,
        size_bytes=size_bytes,
        sha256=sha256,
        etag=_as_str(raw.get("etag")),
        credential=credential,
    )


def _extract_connection_string(credential: dict[str, Any] | None) -> str:
    if not isinstance(credential, dict):
        return ""
    value = credential.get("connection_string")
    if value is None:
        return ""
    return str(value).strip()


def _as_int(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(value)
    except (TypeError, ValueError):
        return None


def _as_str(value: Any) -> str | None:
    if value is None:
        return None
    if isinstance(value, str):
        return value
    return str(value)
