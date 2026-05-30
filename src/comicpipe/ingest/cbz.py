from __future__ import annotations

import zipfile
from pathlib import Path

from comicpipe.ingest.archive import ingest_archive
from comicpipe.ingest.result import IngestResult


def ingest_cbz(source: Path, work_dir: Path) -> IngestResult:
    return ingest_archive(zipfile.ZipFile, source, work_dir)
