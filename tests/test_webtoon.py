import numpy as np
from PIL import Image

from comicpipe.detect.webtoon import (
    _MIN_PANEL_HEIGHT,
    _content_bands,
    _merge_slivers,
    WebtoonSegmenter,
)


def _strip_with_gutters(tmp_path):
    # 100 wide x 300 tall. Content bands have intra-row variation (a horizontal
    # ramp across columns => high per-row std), so they read as content; the
    # gutters are uniform white (zero std), so they read as cuts.
    arr = np.full((300, 100, 3), 255, dtype=np.uint8)  # white = gutters
    ramp = np.tile(np.arange(100, dtype=np.uint8), (1, 1))[0]  # 0..99 across columns
    for top, bottom in [(0, 90), (110, 200), (220, 300)]:
        arr[top:bottom, :, 0] = ramp  # vary the red channel across columns
        arr[top:bottom, :, 1] = 0
    p = tmp_path / "page_0001.png"
    Image.fromarray(arr).save(p)
    return p


def test_webtoon_cuts_at_blank_gutters(tmp_path):
    page = _strip_with_gutters(tmp_path)
    seg = WebtoonSegmenter().segment([page])[0]
    assert [p.order for p in seg.panels] == [0, 1, 2]
    assert len(seg.panels) == 3
    for p in seg.panels:
        xs = [pt[0] for pt in p.points]
        assert min(xs) == 0 and max(xs) == 100
    assert seg.confidence >= 0.8


def test_merge_slivers_folds_thin_band_into_previous():
    # A thin caption band between two real panels merges UP into the panel above
    # (the one it annotates and reads just before).
    tall = _MIN_PANEL_HEIGHT * 10
    bands = [(0, tall), (tall + 10, tall + 22), (tall + 30, tall + 30 + tall)]
    assert _merge_slivers(bands) == [(0, tall + 22), (tall + 30, tall + 30 + tall)]


def test_merge_slivers_folds_leading_thin_band_into_next():
    # A thin band at the very top (no panel above) merges DOWN into the next.
    tall = _MIN_PANEL_HEIGHT * 10
    assert _merge_slivers([(0, 12), (30, 30 + tall)]) == [(0, 30 + tall)]


def test_merge_slivers_leaves_real_panels_untouched():
    tall = _MIN_PANEL_HEIGHT * 10
    bands = [(0, tall), (tall + 20, tall + 20 + tall)]
    assert _merge_slivers(bands) == bands


def test_merge_slivers_single_thin_band_kept():
    # Nothing to merge into; a lone band is emitted as-is (the empty-page guard
    # in the pipeline still ensures the page is never dropped).
    assert _merge_slivers([(0, 10)]) == [(0, 10)]


def test_content_bands_merges_caption_sliver(tmp_path):
    gray = np.full((600, 50), 128.0)  # uniform => blank/gutter everywhere

    def fill(top, bottom):  # per-row variation => reads as content
        gray[top:bottom, :] = np.tile(np.arange(50), (bottom - top, 1))

    fill(0, 200)      # real panel
    fill(250, 262)    # 12px caption sliver between gutters
    fill(300, 600)    # real panel
    assert _content_bands(gray) == [(0, 262), (300, 600)]
