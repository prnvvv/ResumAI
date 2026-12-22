from __future__ import annotations

import os
import shutil
import uuid
from abc import ABC, abstractmethod
from pathlib import Path

from app.domain.errors import StorageError
from app.parsers.base import DocumentParser  # noqa: F401  (kept for type checkers)


class StorageBackend(ABC):
    """Private document storage interface.

    Implementations must never expose internal paths to clients; files are
    streamed through the API after authorization checks.
    """

    @abstractmethod
    def save(self, storage_path: str, source_path: Path) -> None:
        """Persist source_path under the private storage key."""

    @abstractmethod
    def delete(self, storage_path: str) -> bool:
        """Delete the stored object if present. Return True when removed."""

    @abstractmethod
    def exists(self, storage_path: str) -> bool:
        """Return True when the object exists in private storage."""

    @abstractmethod
    def resolve_path(self, storage_path: str) -> Path:
        """Return a safe local path for streaming the stored object."""

    @abstractmethod
    def open_bytes(self, storage_path: str) -> bytes:
        """Return the stored object bytes (used by tests and small previews)."""

    @abstractmethod
    def open_stream(self, storage_path: str) -> object:
        """Return a readable binary stream for the stored object."""


class LocalStorage(StorageBackend):
    """Private local filesystem storage rooted at a configured directory."""

    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def _resolve(self, storage_path: str) -> Path:
        candidate = (self.root / storage_path).resolve()
        if candidate != self.root and self.root not in candidate.parents:
            raise StorageError("Invalid storage path.")
        return candidate

    def save(self, storage_path: str, source_path: Path) -> None:
        destination = self._resolve(storage_path)
        try:
            destination.parent.mkdir(parents=True, exist_ok=True)
            tmp_destination = destination.with_name(f".{destination.name}.{uuid.uuid4().hex}.tmp")
            shutil.copyfile(source_path, tmp_destination)
            os.replace(tmp_destination, destination)
        except StorageError:
            raise
        except OSError as exc:
            raise StorageError("The file could not be written to storage.") from exc

    def delete(self, storage_path: str) -> bool:
        target = self._resolve(storage_path)
        try:
            target.unlink(missing_ok=True)
            return True
        except OSError as exc:
            raise StorageError("The stored file could not be removed.") from exc

    def exists(self, storage_path: str) -> bool:
        return self._resolve(storage_path).is_file()

    def resolve_path(self, storage_path: str) -> Path:
        target = self._resolve(storage_path)
        if not target.is_file():
            raise StorageError("The stored file is missing.")
        return target

    def open_bytes(self, storage_path: str) -> bytes:
        try:
            return self.resolve_path(storage_path).read_bytes()
        except OSError as exc:
            raise StorageError("The stored file could not be read.") from exc

    def open_stream(self, storage_path: str) -> object:
        try:
            return self.resolve_path(storage_path).open("rb")
        except OSError as exc:
            raise StorageError("The stored file could not be read.") from exc


def build_storage_backend(backend: str, root: Path) -> StorageBackend:
    """Create the configured storage backend."""
    if backend.lower() == "local":
        return LocalStorage(root)
    raise StorageError(
        f"Unsupported storage backend '{backend}'. Use 'local' or add an adapter.",
        details={"storage_backend": backend},
    )
