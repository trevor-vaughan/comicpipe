from __future__ import annotations

from pathlib import Path
from typing import Protocol

from comicpipe.detect.magi import sort_boxes_ltr
from comicpipe.detect.quality import full_page_segmentation, is_low_quality_segmentation
from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation
from comicpipe.detect.western import _confidence


class _MagiDetector(Protocol):
    def detect_page(self, page: Path) -> PageSegmentation: ...


def _xywh(panel: DetectedPanel) -> list[int]:
    xs = [p[0] for p in panel.points]
    ys = [p[1] for p in panel.points]
    return [min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys)]


def resolve_western(
    seg: PageSegmentation,
    page: Path,
    magi: _MagiDetector,
    threshold: float = 0.6,
) -> PageSegmentation:
    """Escalation ladder for one Western page:
    1. Kumiko confident (>= threshold) -> accept its boxes as-is.
    2. Else re-detect with Magi, re-sort LTR; accept if no longer low quality.
    3. Else collapse to a single full-page frame.
    Magi detection failures fall through to the full-page frame (a Western book
    must never hard-fail because Magi is unavailable)."""
    if seg.confidence >= threshold:
        return seg

    try:
        detected = magi.detect_page(page)
    except Exception:
        return full_page_segmentation(seg)

    panels = sort_boxes_ltr(detected.panels)
    boxes = [_xywh(p) for p in panels]
    redet = PageSegmentation(
        detected.image, detected.width, detected.height, panels,
        _confidence(boxes, detected.width, detected.height),
    )
    if not is_low_quality_segmentation(redet):
        return redet
    return full_page_segmentation(redet)
