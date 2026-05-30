from __future__ import annotations

from collections import Counter
from pathlib import Path
from typing import TYPE_CHECKING

from comicpipe.classify import WESTERN, classify
from comicpipe.detect.pipeline import segment_book
from comicpipe.emitters.acbf import emit_acbf
from comicpipe.emitters.cbz import emit_cbz
from comicpipe.ingest import ingest
from comicpipe.ingest.result import hash_file, hash_folder
from comicpipe.manifest import Manifest
from comicpipe.orchestrator.factory import build_segmenter
from comicpipe.orchestrator.report import BookResult, RunReport

if TYPE_CHECKING:
    from comicpipe.detect.western_resolve import _MagiDetector

_BOOK_SUFFIXES = {".cbz", ".zip", ".cbr", ".rar", ".pdf", ".epub"}


def _western_magi_detector() -> "_MagiDetector":
    """Magi instance used as the Western lane's low-confidence panel detector.
    Separate hook so tests can inject a fake without a GPU."""
    from comicpipe.detect.magi import MagiSegmenter

    return MagiSegmenter()


def source_hash(source: Path) -> str:
    return hash_folder(source) if source.is_dir() else hash_file(source)


def book_id(source: Path) -> str:
    """Stable per-book identifier used for the output dir and artifact names. A
    directory keeps its plain name; a file is disambiguated by its suffix so that
    a folder `x`, `x.cbz`, and `x.pdf` in one library do not collide on `x`."""
    if source.is_dir():
        return source.name
    return f"{source.stem}_{source.suffix.lstrip('.').lower()}"


def process_book(
    source: Path,
    work_root: Path,
    out_dir: Path,
    threshold: float = 0.6,
    lane_override: str | None = None,
) -> BookResult:
    """Run one source end to end, isolating any failure into the returned result.
    Skips (status ok, reason 'cached') when a manifest with the same source hash
    already exists."""
    bid = book_id(source)
    book_out = out_dir / bid
    manifest_path = book_out / "manifest.json"
    try:
        sh = source_hash(source)
        if manifest_path.exists() and Manifest.load(manifest_path).source_hash == sh:
            return BookResult(bid, "ok", "cached")

        result = ingest(source, work_root / bid)
        lane = lane_override or classify(result)
        segmenter = build_segmenter(lane, result.meta)
        magi_detector = _western_magi_detector() if lane == WESTERN else None
        manifest = segment_book(
            bid, lane, result.source_hash, result.pages, segmenter,
            threshold, magi_detector=magi_detector,
        )
        manifest.metadata = result.meta
        book_out.mkdir(parents=True, exist_ok=True)
        manifest.save(manifest_path)
        emit_cbz(manifest, work_root / bid, book_out / f"{bid}.panels.cbz")
        emit_acbf(manifest, work_root / bid, book_out)
        review = [
            page.image
            for page in manifest.pages
            if any(panel.confidence < threshold for panel in page.panels)
        ]
        provenance = Counter(
            panel.provenance for page in manifest.pages for panel in page.panels
        )
        return BookResult(bid, "ok", review_pages=review,
                          provenance=dict(provenance),
                          detector_failures=dict(manifest.detector_failures))
    except NotImplementedError as exc:
        return BookResult(bid, "skipped", str(exc))
    except Exception as exc:  # per-book isolation: record, never abort the batch
        return BookResult(bid, "failed", f"{type(exc).__name__}: {exc}")


def _iter_books(library_dir: Path) -> list[Path]:
    books: list[Path] = []
    for entry in sorted(library_dir.iterdir()):
        if entry.is_dir() or entry.suffix.lower() in _BOOK_SUFFIXES:
            books.append(entry)
    return books


def process_library(
    library_dir: Path,
    work_root: Path,
    out_dir: Path,
    threshold: float = 0.6,
    lane_override: str | None = None,
) -> RunReport:
    report = RunReport()
    for source in _iter_books(library_dir):
        report.results.append(
            process_book(source, work_root, out_dir, threshold, lane_override)
        )
    return report
