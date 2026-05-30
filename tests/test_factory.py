import pytest

from comicpipe.classify import MANGA, WEBTOON, WESTERN
from comicpipe.detect.western import KumikoSegmenter
from comicpipe.detect.webtoon import WebtoonSegmenter
from comicpipe.orchestrator.factory import build_segmenter


def test_factory_western_returns_kumiko():
    assert isinstance(build_segmenter(WESTERN, {}), KumikoSegmenter)


def test_factory_webtoon_returns_webtoon():
    assert isinstance(build_segmenter(WEBTOON, {}), WebtoonSegmenter)


def test_factory_manga_returns_magi():
    from comicpipe.detect.magi import MagiSegmenter

    assert isinstance(build_segmenter(MANGA, {"manga": "YesAndRightToLeft"}), MagiSegmenter)


def test_factory_unknown_lane_raises_value_error():
    with pytest.raises(ValueError):
        build_segmenter("martian", {})
