from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image

from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation

_UNIFORM_STD = 4.0      # a row is a "blank gutter" if its pixel std-dev is below this
_MIN_BAND = 8           # ignore content bands shorter than this many rows
_MIN_PANEL_HEIGHT = 40  # a content band shorter than this is a caption/footnote,
                        # merged into a neighbour rather than emitted as its own
                        # thin frame. Real webtoon panels are far taller; the
                        # observed slivers (a "* footnote" line, a "To be
                        # continued" line) were 9-16px. Tunable.


def _merge_slivers(bands: list[tuple[int, int]]) -> list[tuple[int, int]]:
    """Fold a too-thin content band (a caption or footnote line sitting in its
    own gutter) into an adjacent panel instead of emitting it as a sliver frame.
    A thin band merges into the panel ABOVE it — the one it annotates, read just
    before it; a thin band at the very top, with no panel above, merges into the
    panel below. Bands at or above _MIN_PANEL_HEIGHT are real panels, left as is.
    No content is dropped: the caption stays inside the merged frame."""
    out: list[tuple[int, int]] = []
    for top, bottom in bands:
        if bottom - top < _MIN_PANEL_HEIGHT and out:
            out[-1] = (out[-1][0], bottom)
        else:
            out.append((top, bottom))
    if len(out) >= 2 and out[0][1] - out[0][0] < _MIN_PANEL_HEIGHT:
        out[1] = (out[0][0], out[1][1])
        out = out[1:]
    return out


def _content_bands(gray: np.ndarray) -> list[tuple[int, int]]:
    """Return (top, bottom) row ranges of content, splitting at blank gutters and
    folding caption-sized slivers into their neighbours."""
    row_std: np.ndarray = gray.std(axis=1)
    is_content = row_std >= _UNIFORM_STD
    bands: list[tuple[int, int]] = []
    start: int | None = None
    for y, content in enumerate(is_content):
        if content and start is None:
            start = y
        elif not content and start is not None:
            if y - start >= _MIN_BAND:
                bands.append((start, y))
            start = None
    if start is not None and len(is_content) - start >= _MIN_BAND:
        bands.append((start, len(is_content)))
    return _merge_slivers(bands)


class WebtoonSegmenter:
    def segment(self, pages: list[Path]) -> list[PageSegmentation]:
        results: list[PageSegmentation] = []
        for page in pages:
            with Image.open(page) as im:
                rgb = im.convert("RGB")
                w, h = rgb.size
                gray: np.ndarray = np.asarray(rgb).mean(axis=2)
            bands = _content_bands(gray)
            panels = [
                DetectedPanel(
                    points=[[0, top], [w, top], [w, bottom], [0, bottom]],
                    order=i,
                )
                for i, (top, bottom) in enumerate(bands)
            ]
            confidence = 0.9 if panels else 0.3
            results.append(PageSegmentation(page.name, w, h, panels, confidence))
        return results
