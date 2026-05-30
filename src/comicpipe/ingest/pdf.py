from __future__ import annotations

from pathlib import Path

import pypdfium2 as pdfium

from comicpipe.ingest.result import IngestResult, hash_file


def ingest_pdf(source: Path, work_dir: Path, scale: float = 2.0) -> IngestResult:
    """Render each PDF page to a PNG in work_dir at the given render scale."""
    work_dir.mkdir(parents=True, exist_ok=True)
    pages: list[Path] = []
    pdf = pdfium.PdfDocument(source)
    try:
        for i in range(len(pdf)):
            bitmap = pdf[i].render(scale=scale)
            try:
                dest = work_dir / f"page_{i + 1:04d}.png"
                bitmap.to_pil().save(dest)
                pages.append(dest)
            finally:
                bitmap.close()
    finally:
        pdf.close()
    return IngestResult(pages=pages, meta={}, source_hash=hash_file(source))
