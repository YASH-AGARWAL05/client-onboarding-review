"""Private storage interface; local disk is the Phase 3 implementation."""

import os
from pathlib import Path
from typing import Protocol
from uuid import uuid4


class Storage(Protocol):
    def save(self, content: bytes, suffix: str) -> str: ...
    def read(self, key: str) -> bytes: ...
    def path(self, key: str) -> Path: ...
    def delete(self, key: str) -> None: ...


class LocalStorage:
    def __init__(self, root: Path | None = None) -> None:
        self.root = root or Path(os.getenv("STORAGE_ROOT", Path(__file__).resolve().parents[2] / "private-storage"))
        self.root.mkdir(parents=True, exist_ok=True)

    def path(self, key: str) -> Path:
        if not key or "/" in key or "\\" in key or key.startswith("."):
            raise ValueError("Invalid storage key")
        return self.root / key

    def save(self, content: bytes, suffix: str) -> str:
        if suffix not in {".pdf", ".txt"}:
            raise ValueError("Unsupported storage suffix")
        key = f"{uuid4().hex}{suffix}"
        target = self.path(key)
        temporary = target.with_suffix(target.suffix + ".tmp")
        with temporary.open("xb") as handle:
            handle.write(content)
        temporary.replace(target)
        return key

    def read(self, key: str) -> bytes:
        return self.path(key).read_bytes()

    def delete(self, key: str) -> None:
        self.path(key).unlink(missing_ok=True)


def get_storage() -> Storage:
    return LocalStorage()
