from comicpipe.detect.magi import MagiSegmenter, _to_panel
from comicpipe.synthetic import make_page


class _FakeMagi:
    """Stand-in for the real Magi model: yields canned panel boxes for each image
    in call order (so it works across chunked calls), and records the shapes and
    per-call batch sizes it was handed so we can assert the input contract."""

    def __init__(self, panels_per_image):
        self._queue = list(panels_per_image)
        self.seen_shapes = []
        self.batch_sizes = []

    def predict_detections_and_associations(self, images):
        self.batch_sizes.append(len(images))
        self.seen_shapes.extend(img.shape for img in images)
        return [{"panels": self._queue.pop(0)} for _ in images]


def _page(tmp_path, name, panels):
    path = tmp_path / name
    make_page(panels, [(200, 50, 50)] * len(panels), size=(600, 900), path=path)
    return path


def test_maps_boxes_to_ordered_polygons(tmp_path):
    page = _page(tmp_path, "page_0001.png", [(0, 0, 600, 400)])
    fake = _FakeMagi([[[10, 20, 110, 220]]])
    segs = MagiSegmenter(model=fake).segment([page])

    assert len(segs) == 1
    seg = segs[0]
    assert seg.image == "page_0001.png"
    assert (seg.width, seg.height) == (600, 900)
    assert len(seg.panels) == 1
    assert seg.panels[0].order == 0
    assert seg.panels[0].points == [[10, 20], [110, 20], [110, 220], [10, 220]]
    assert seg.confidence == 1.0


def test_order_follows_magi_panel_sequence(tmp_path):
    page = _page(tmp_path, "p.png", [(0, 0, 600, 400)])
    # Magi returns panels already in manga (RTL) reading order; we preserve it.
    fake = _FakeMagi([[[300, 0, 600, 100], [0, 0, 300, 100], [0, 200, 600, 400]]])
    seg = MagiSegmenter(model=fake).segment([page])[0]
    assert [p.order for p in seg.panels] == [0, 1, 2]
    assert seg.panels[0].points[0][0] == 300  # first panel is the right-hand one


def test_zero_panels_gives_zero_confidence(tmp_path):
    page = _page(tmp_path, "p.png", [(0, 0, 600, 400)])
    seg = MagiSegmenter(model=_FakeMagi([[]])).segment([page])[0]
    assert seg.panels == []
    assert seg.confidence == 0.0


def test_multipage_maps_each_page_to_its_result(tmp_path):
    p1 = _page(tmp_path, "page_0001.png", [(0, 0, 600, 400)])
    p2 = _page(tmp_path, "page_0002.png", [(0, 0, 600, 400)])
    fake = _FakeMagi([[[0, 0, 100, 100]], [[0, 0, 50, 50], [50, 50, 100, 100]]])
    segs = MagiSegmenter(model=fake).segment([p1, p2])
    assert [len(s.panels) for s in segs] == [1, 2]
    assert fake.seen_shapes[0] == (900, 600, 3)  # RGB uint8 HxWx3


def test_empty_pages_returns_empty():
    assert MagiSegmenter(model=_FakeMagi([])).segment([]) == []


def test_segments_in_bounded_chunks_not_one_giant_batch(tmp_path):
    """A whole manga volume must not be inferred in a single call (that OOMs the
    GPU). Pages are processed in chunks of at most batch_size, while results
    still map 1:1 to pages in order."""
    pages = [_page(tmp_path, f"page_{i:04d}.png", [(0, 0, 600, 400)]) for i in range(5)]
    fake = _FakeMagi([[[i, 0, i + 10, 10]] for i in range(5)])
    segs = MagiSegmenter(model=fake, batch_size=2).segment(pages)

    assert [s.image for s in segs] == [f"page_{i:04d}.png" for i in range(5)]
    assert [s.panels[0].points[0][0] for s in segs] == [0, 1, 2, 3, 4]
    assert fake.batch_sizes == [2, 2, 1]  # 5 pages, chunk of 2 -> 2+2+1, never 5


def test_to_panel_clamps_out_of_bounds_boxes():
    panel = _to_panel([-5.0, -5.0, 700.0, 950.0], width=600, height=900, order=2)
    assert panel.points == [[0, 0], [600, 0], [600, 900], [0, 900]]
    assert panel.order == 2


def test_detect_page_maps_single_page_via_model(tmp_path):
    page = _page(tmp_path, "page_0001.png", [(0, 0, 600, 400)])
    fake = _FakeMagi([[[10, 20, 110, 220]]])
    seg = MagiSegmenter(model=fake).detect_page(page)
    assert seg.image == "page_0001.png"
    assert (seg.width, seg.height) == (600, 900)
    assert len(seg.panels) == 1
    assert seg.panels[0].points == [[10, 20], [110, 20], [110, 220], [10, 220]]
    assert seg.confidence == 1.0


def test_sort_boxes_ltr_orders_grid_row_major():
    from comicpipe.detect.magi import sort_boxes_ltr
    from comicpipe.detect.segmentation import DetectedPanel

    def box(x, y, w, h, order):
        return DetectedPanel(points=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]], order=order)

    # given out of order: bottom-right, top-right, top-left, bottom-left
    panels = [box(500, 500, 400, 400, 0), box(500, 0, 400, 400, 1),
              box(0, 0, 400, 400, 2), box(0, 500, 400, 400, 3)]
    out = sort_boxes_ltr(panels)
    # row-major LTR: top-left, top-right, bottom-left, bottom-right
    origins = [(p.points[0][0], p.points[0][1]) for p in out]
    assert origins == [(0, 0), (500, 0), (0, 500), (500, 500)]
    assert [p.order for p in out] == [0, 1, 2, 3]


def test_sort_boxes_ltr_wide_bottom_under_two_top():
    from comicpipe.detect.magi import sort_boxes_ltr
    from comicpipe.detect.segmentation import DetectedPanel

    def box(x, y, w, h, order):
        return DetectedPanel(points=[[x, y], [x + w, y], [x + w, y + h], [x, y + h]], order=order)

    panels = [box(0, 600, 900, 300, 0),   # wide bottom
              box(480, 0, 420, 500, 1),    # top-right
              box(0, 0, 450, 500, 2)]      # top-left
    out = sort_boxes_ltr(panels)
    origins = [(p.points[0][0], p.points[0][1]) for p in out]
    assert origins == [(0, 0), (480, 0), (0, 600)]


def test_factory_import_does_not_pull_torch():
    # The factory imports magi for every lane; torch/transformers must stay lazy
    # so the base (non-[gpu]) install imports cleanly. Run in a fresh interpreter
    # so the check holds regardless of what other tests imported.
    import subprocess
    import sys

    code = (
        "import sys; import comicpipe.orchestrator.factory; "
        "assert 'torch' not in sys.modules, 'torch imported eagerly'; "
        "assert 'transformers' not in sys.modules, 'transformers imported eagerly'"
    )
    result = subprocess.run(
        [sys.executable, "-c", code], capture_output=True, text=True
    )
    assert result.returncode == 0, result.stderr
