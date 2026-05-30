from __future__ import annotations

from pathlib import Path

from comicpipe.classify import MANGA, WEBTOON, WESTERN
from comicpipe.detect.quality import full_page_segmentation
from comicpipe.detect.segmentation import PageSegmentation, Segmenter
from comicpipe.detect.western_resolve import _MagiDetector, resolve_western
from comicpipe.manifest import Manifest, Page, Panel

_VALID_LANES = {WESTERN, WEBTOON, MANGA}


def _provenance(lane: str, original: PageSegmentation, resolved: PageSegmentation) -> str:
    """Tag where a resolved page's panels came from. A Western page that became a
    single full-page frame is 'full-page'; one re-detected by Magi (panels differ
    from Kumiko's original) is 'magi-western'; otherwise the lane name."""
    if lane != WESTERN:
        return lane
    full_frame = [
        [0, 0], [resolved.width, 0], [resolved.width, resolved.height], [0, resolved.height]
    ]
    if len(resolved.panels) == 1 and resolved.panels[0].points == full_frame:
        return "full-page"
    if resolved.panels and resolved.panels != original.panels:
        return "magi-western"
    return lane


def segment_book(
    book_id: str,
    lane: str,
    source_hash: str,
    pages: list[Path],
    segmenter: Segmenter,
    threshold: float = 0.6,
    magi_detector: _MagiDetector | None = None,
) -> Manifest:
    """Run the lane's segmenter over the pages and assemble a Manifest. Western
    low-confidence pages escalate through resolve_western (Kumiko->Magi->full-
    page); other lanes use the segmenter's result directly. Any page with no
    panels is collapsed to a single full-page frame so it is never dropped."""
    if lane not in _VALID_LANES:
        raise ValueError(f"unknown lane: {lane}")
    page_by_name = {p.name: p for p in pages}
    segs: list[PageSegmentation] = segmenter.segment(pages)
    out_pages: list[Page] = []
    for seg in segs:
        page_path = page_by_name.get(seg.image, Path(seg.image))
        if lane == WESTERN and magi_detector is not None:
            resolved = resolve_western(seg, page_path, magi_detector, threshold)
        else:
            resolved = seg
        if not resolved.panels:
            resolved = full_page_segmentation(resolved)
            prov = "full-page"
        else:
            prov = _provenance(lane, seg, resolved)
        panels = [
            Panel(points=p.points, order=p.order,
                  confidence=resolved.confidence, provenance=prov)
            for p in resolved.panels
        ]
        out_pages.append(Page(image=resolved.image, width=resolved.width,
                              height=resolved.height, panels=panels))
    failures = {seg.image: seg.failure for seg in segs if seg.failure}
    return Manifest(book_id=book_id, lane=lane, source_hash=source_hash,
                    pages=out_pages, detector_failures=failures)
