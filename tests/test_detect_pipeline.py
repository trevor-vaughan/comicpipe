import pytest

from comicpipe.classify import WESTERN
from comicpipe.detect import segment_book
from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation
from comicpipe.manifest import Manifest


class _StubSegmenter:
    def __init__(self, segs):
        self._segs = segs

    def segment(self, pages):
        return self._segs


def test_segment_book_builds_manifest_from_segmentation(tmp_path):
    pages = [tmp_path / "page_0001.png"]
    seg = PageSegmentation(
        image="page_0001.png", width=100, height=300,
        panels=[
            DetectedPanel(points=[[0, 0], [100, 0], [100, 100], [0, 100]], order=0),
            DetectedPanel(points=[[0, 200], [100, 200], [100, 300], [0, 300]], order=1),
        ],
        confidence=0.95,
    )
    manifest = segment_book(
        book_id="bk", lane=WESTERN, source_hash="h", pages=pages,
        segmenter=_StubSegmenter([seg]),
    )
    assert isinstance(manifest, Manifest)
    assert manifest.book_id == "bk"
    assert manifest.lane == WESTERN
    assert len(manifest.pages) == 1
    page = manifest.pages[0]
    assert page.image == "page_0001.png"
    assert [p.order for p in page.panels] == [0, 1]
    assert all(p.provenance == "western" for p in page.panels)
    assert all(p.confidence == 0.95 for p in page.panels)


def test_segment_book_unknown_lane_raises(tmp_path):
    with pytest.raises(ValueError):
        segment_book(book_id="b", lane="martian", source_hash="h",
                     pages=[tmp_path / "p.png"], segmenter=None)


def test_segment_book_manga_lane_not_routed_through_western_resolve(tmp_path):
    # Non-Western lanes pass no magi_detector, so they use the segmenter result
    # directly: provenance stays the lane name, never magi-western or full-page,
    # and the Magi fallback is never engaged.
    from comicpipe.classify import MANGA

    pages = [tmp_path / "page_0001.png"]
    seg = PageSegmentation(
        image="page_0001.png", width=100, height=300,
        panels=[DetectedPanel(points=[[0, 0], [100, 0], [100, 300], [0, 300]], order=0)],
        confidence=1.0,
    )
    manifest = segment_book(
        book_id="bk", lane=MANGA, source_hash="h", pages=pages,
        segmenter=_StubSegmenter([seg]),
    )
    assert manifest.lane == MANGA
    assert all(p.provenance == "manga" for p in manifest.pages[0].panels)


def test_segment_book_empty_page_collapses_to_full_page_any_lane(tmp_path):
    # A page the detector returns no panels for (e.g. a manga prose/title page
    # Magi cannot segment) must still appear in guided view as one full-page
    # frame, never be dropped. This holds for non-Western lanes too.
    from comicpipe.classify import MANGA

    pages = [tmp_path / "page_0001.png", tmp_path / "page_0002.png"]
    segs = [
        PageSegmentation(
            image="page_0001.png", width=200, height=400,
            panels=[DetectedPanel(points=[[0, 0], [200, 0], [200, 400], [0, 400]], order=0)],
            confidence=1.0,
        ),
        PageSegmentation(image="page_0002.png", width=200, height=400, panels=[], confidence=1.0),
    ]
    manifest = segment_book(
        book_id="bk", lane=MANGA, source_hash="h", pages=pages,
        segmenter=_StubSegmenter(segs),
    )
    assert len(manifest.pages) == 2
    blank = manifest.pages[1]
    assert blank.image == "page_0002.png"
    assert len(blank.panels) == 1
    assert blank.panels[0].points == [[0, 0], [200, 0], [200, 400], [0, 400]]
    assert blank.panels[0].order == 0
    assert blank.panels[0].provenance == "full-page"


def test_segment_book_collects_detector_failures(tmp_path):
    pages = [tmp_path / "page_0001.png", tmp_path / "page_0002.png"]
    good = PageSegmentation(
        image="page_0001.png", width=100, height=300,
        panels=[DetectedPanel(points=[[0, 0], [100, 0], [100, 300], [0, 300]], order=0)],
        confidence=1.0,
    )
    failed = PageSegmentation(image="page_0002.png", width=0, height=0,
                              panels=[], confidence=0.0, failure="kumiko-timeout")
    manifest = segment_book(
        book_id="bk", lane=WESTERN, source_hash="h", pages=pages,
        segmenter=_StubSegmenter([good, failed]),
    )
    assert manifest.detector_failures == {"page_0002.png": "kumiko-timeout"}


def test_segment_book_western_collapses_low_quality_to_full_page(tmp_path):
    from comicpipe.classify import WESTERN
    from comicpipe.detect.pipeline import segment_book
    from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation

    page = tmp_path / "page_0001.png"
    page.write_bytes(b"x")

    class _LowKumiko:
        def segment(self, pages):
            # one tiny fragment -> low quality, conf below threshold
            p = DetectedPanel(points=[[10, 10], [60, 10], [60, 60], [10, 60]], order=0)
            return [PageSegmentation("page_0001.png", 1000, 1500, [p], 0.3)]

    class _EmptyMagi:
        def detect_page(self, page):
            return PageSegmentation("page_0001.png", 1000, 1500, [], 0.0)

    manifest = segment_book(
        "bk", WESTERN, "h", [page], _LowKumiko(), threshold=0.6,
        magi_detector=_EmptyMagi(),
    )
    pg = manifest.pages[0]
    assert len(pg.panels) == 1
    assert pg.panels[0].points == [[0, 0], [1000, 0], [1000, 1500], [0, 1500]]
    assert pg.panels[0].provenance == "full-page"
