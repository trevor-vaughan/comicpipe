from __future__ import annotations

import shutil
from pathlib import Path

from comicpipe.ingest.result import IMAGE_EXTS, IngestResult, hash_folder, natural_key


def ingest_folder(source: Path, work_dir: Path) -> IngestResult:
    """Copy image files from a folder into work_dir under normalized,
    sequential names in sorted (lexical) order."""
    work_dir.mkdir(parents=True, exist_ok=True)
    images = sorted(
        (p for p in source.iterdir() if p.is_file() and p.suffix.lower() in IMAGE_EXTS),
        key=lambda p: natural_key(p.name),
    )
    pages: list[Path] = []
    for i, img in enumerate(images, start=1):
        dest = work_dir / f"page_{i:04d}{img.suffix.lower()}"
        shutil.copy(img, dest)
        pages.append(dest)
    return IngestResult(pages=pages, meta={}, source_hash=hash_folder(source))
