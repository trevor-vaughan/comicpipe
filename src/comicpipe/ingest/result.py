from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from pathlib import Path

IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp", ".gif", ".bmp"}


@dataclass
class IngestResult:
    pages: list[Path]
    meta: dict[str, str] = field(default_factory=dict)
    source_hash: str = ""


def hash_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def hash_folder(folder: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(folder.rglob("*")):
        if p.is_file():
            h.update(p.relative_to(folder).as_posix().encode("utf-8"))
            h.update(b"\x00")
            h.update(str(p.stat().st_size).encode("utf-8"))
            h.update(b"\x00")
    return h.hexdigest()


def natural_key(name: str) -> list[object]:
    """Sort key that orders embedded numbers numerically: 1, 2, 10 (not 1, 10, 2)."""
    return [
        int(token) if token.isdigit() else token.lower()
        for token in re.split(r"(\d+)", name)
    ]
