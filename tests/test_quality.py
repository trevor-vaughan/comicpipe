from comicpipe.detect.quality import full_page_segmentation, is_low_quality_segmentation
from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation


def _panel(x, y, w, h, order=0):
    return DetectedPanel(points=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]], order=order)


def _seg(panels, w=1000, h=1500, conf=0.5):
    return PageSegmentation("page_0001.png", w, h, panels, conf)


def test_full_page_splash_is_not_low_quality():
    # one panel covering ~the whole page: a real splash, leave it alone
    seg = _seg([_panel(0, 0, 1000, 1500)])
    assert is_low_quality_segmentation(seg) is False


def test_clean_grid_is_not_low_quality():
    panels = [_panel(0, 0, 1000, 700, 0), _panel(0, 750, 480, 700, 1), _panel(520, 750, 480, 700, 2)]
    assert is_low_quality_segmentation(_seg(panels)) is False


def test_few_small_fragments_is_low_quality():
    # decorative-page signature: 2 small boxes covering little of the page
    panels = [_panel(100, 100, 150, 150, 0), _panel(700, 200, 120, 120, 1)]
    assert is_low_quality_segmentation(_seg(panels)) is True


def test_no_panels_is_low_quality():
    assert is_low_quality_segmentation(_seg([])) is True


def test_full_page_segmentation_replaces_panels_with_one_frame():
    seg = _seg([_panel(100, 100, 150, 150, 0), _panel(700, 200, 120, 120, 1)])
    out = full_page_segmentation(seg)
    assert len(out.panels) == 1
    assert out.panels[0].points == [[0, 0], [1000, 0], [1000, 1500], [0, 1500]]
    assert out.panels[0].order == 0
    assert out.confidence == 1.0
    assert out.image == "page_0001.png" and (out.width, out.height) == (1000, 1500)
