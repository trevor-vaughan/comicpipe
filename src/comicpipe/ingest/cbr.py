from __future__ import annotations

from pathlib import Path

import rarfile

from comicpipe.ingest.archive import ingest_archive
from comicpipe.ingest.result import IngestResult


def ingest_cbr(source: Path, work_dir: Path) -> IngestResult:
    """Decode a CBR/RAR. Requires a rarfile backend (e.g. bsdtar). If none is
    installed, rarfile raises rarfile.RarCannotExec, surfaced to the caller."""
    return ingest_archive(rarfile.RarFile, source, work_dir)
