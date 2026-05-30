from __future__ import annotations

from pathlib import Path

from comicpipe.ingest.cbr import ingest_cbr
from comicpipe.ingest.cbz import ingest_cbz
from comicpipe.ingest.epub import ingest_epub
from comicpipe.ingest.folder import ingest_folder
from comicpipe.ingest.pdf import ingest_pdf
from comicpipe.ingest.result import IngestResult


def ingest(source: Path, work_dir: Path) -> IngestResult:
    """Route a source to its decoder. Folders -> folder decoder; otherwise by
    suffix: .cbz/.zip, .cbr/.rar, .pdf, .epub. Raises ValueError for anything
    else."""
    if source.is_dir():
        return ingest_folder(source, work_dir)
    suffix = source.suffix.lower()
    if suffix in (".cbz", ".zip"):
        return ingest_cbz(source, work_dir)
    if suffix in (".cbr", ".rar"):
        return ingest_cbr(source, work_dir)
    if suffix == ".pdf":
        return ingest_pdf(source, work_dir)
    if suffix == ".epub":
        return ingest_epub(source, work_dir)
    raise ValueError(f"unsupported source type: {source.name}")
