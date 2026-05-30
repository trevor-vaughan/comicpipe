from comicpipe.classify import MANGA, WEBTOON, WESTERN, classify
from comicpipe.ingest.result import IngestResult
from comicpipe.synthetic import make_page


def _pages(tmp_path, size, n=2):
    out = []
    for i in range(n):
        p = tmp_path / f"page_{i + 1:04d}.png"
        make_page([(0, 0, size[0] // 2, size[1] // 2)], [(0, 0, 0)], size=size, path=p)
        out.append(p)
    return out


def test_classify_webtoon_by_tall_aspect(tmp_path):
    result = IngestResult(pages=_pages(tmp_path, (200, 1000)), meta={})  # ratio 5
    assert classify(result) == WEBTOON


def test_classify_manga_by_metadata(tmp_path):
    result = IngestResult(
        pages=_pages(tmp_path, (800, 1200)),  # ratio 1.5
        meta={"manga": "YesAndRightToLeft", "language": "ja"},
    )
    assert classify(result) == MANGA


def test_classify_manga_by_language_only(tmp_path):
    result = IngestResult(pages=_pages(tmp_path, (800, 1200)), meta={"language": "ja"})
    assert classify(result) == MANGA


def test_classify_defaults_to_western(tmp_path):
    result = IngestResult(pages=_pages(tmp_path, (800, 1200)), meta={})
    assert classify(result) == WESTERN
