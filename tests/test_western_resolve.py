from pathlib import Path

from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation
from comicpipe.detect.western_resolve import resolve_western


def _panel(x, y, w, h, order=0):
    return DetectedPanel(points=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]], order=order)


def _seg(panels, conf, w=1000, h=1500):
    return PageSegmentation("page_0001.png", w, h, panels, conf)


class _FakeMagi:
    def __init__(self, seg=None, raises=False):
        self._seg = seg
        self._raises = raises
        self.called = False

    def detect_page(self, page):
        self.called = True
        if self._raises:
            raise RuntimeError("no GPU")
        return self._seg


def test_confident_kumiko_accepted_without_magi():
    magi = _FakeMagi()
    seg = _seg([_panel(0, 0, 500, 1500, 0), _panel(500, 0, 500, 1500, 1)], conf=0.9)
    out = resolve_western(seg, Path("p.png"), magi, threshold=0.6)
    assert magi.called is False
    assert [p.order for p in out.panels] == [0, 1]


def test_low_conf_kumiko_falls_back_to_magi_ltr():
    magi_seg = _seg([_panel(520, 0, 480, 1500, 0), _panel(0, 0, 480, 1500, 1)], conf=0.0)
    magi = _FakeMagi(seg=magi_seg)
    seg = _seg([_panel(100, 100, 120, 120, 0)], conf=0.3)
    out = resolve_western(seg, Path("p.png"), magi, threshold=0.6)
    assert magi.called is True
    assert out.panels[0].points[0][0] == 0
    assert out.panels[1].points[0][0] == 520
    assert len(out.panels) == 2


def test_low_conf_and_magi_empty_collapses_to_full_page():
    magi = _FakeMagi(seg=_seg([], conf=0.0))
    seg = _seg([_panel(100, 100, 120, 120, 0)], conf=0.3)
    out = resolve_western(seg, Path("p.png"), magi, threshold=0.6)
    assert len(out.panels) == 1
    assert out.panels[0].points == [[0, 0], [1000, 0], [1000, 1500], [0, 1500]]


def test_magi_failure_collapses_to_full_page():
    magi = _FakeMagi(raises=True)
    seg = _seg([_panel(100, 100, 120, 120, 0)], conf=0.3)
    out = resolve_western(seg, Path("p.png"), magi, threshold=0.6)
    assert magi.called is True
    assert len(out.panels) == 1
    assert out.panels[0].points == [[0, 0], [1000, 0], [1000, 1500], [0, 1500]]


def test_kumiko_failure_zero_dims_uses_magi_result_dimensions():
    magi_seg = _seg([_panel(10, 10, 50, 50, 0), _panel(900, 1400, 40, 40, 1)], conf=0.0)
    magi = _FakeMagi(seg=magi_seg)
    kumiko_failed = PageSegmentation("page_0001.png", 0, 0, [], 0.0)
    out = resolve_western(kumiko_failed, Path("p.png"), magi, threshold=0.6)
    assert len(out.panels) == 1
    assert out.panels[0].points == [[0, 0], [1000, 0], [1000, 1500], [0, 1500]]
