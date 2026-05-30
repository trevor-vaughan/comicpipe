from __future__ import annotations

from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation

# A page is "low quality" when detection looks like noise rather than a real
# layout: a few small fragments covering little of the page (the decorative /
# title-page signature). A single panel covering most of the page is a genuine
# full-page splash and is NOT low quality. Tunable in the visual loop.
_MIN_COVERAGE = 0.4
_MIN_PANELS_FOR_GRID = 3


def _coverage(seg: PageSegmentation) -> float:
    page_area = max(1, seg.width * seg.height)
    total = 0
    for panel in seg.panels:
        xs = [p[0] for p in panel.points]
        ys = [p[1] for p in panel.points]
        total += (max(xs) - min(xs)) * (max(ys) - min(ys))
    return total / page_area


def is_low_quality_segmentation(
    seg: PageSegmentation,
    *,
    min_coverage: float = _MIN_COVERAGE,
    min_panels_for_grid: int = _MIN_PANELS_FOR_GRID,
) -> bool:
    """True when the segmentation looks like detector noise: no panels, or few
    panels (< min_panels_for_grid) that together cover less than min_coverage of
    the page. A single near-full-page panel (a real splash) is not low quality."""
    if not seg.panels:
        return True
    if len(seg.panels) >= min_panels_for_grid:
        return False
    return _coverage(seg) < min_coverage


def full_page_segmentation(seg: PageSegmentation) -> PageSegmentation:
    """Return a copy of seg whose panels are replaced by a single frame spanning
    the whole page (the correct rendering for splash/title/decorative pages)."""
    frame = DetectedPanel(
        points=[[0, 0], [seg.width, 0], [seg.width, seg.height], [0, seg.height]],
        order=0,
    )
    return PageSegmentation(seg.image, seg.width, seg.height, [frame], 1.0)
