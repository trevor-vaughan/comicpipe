from __future__ import annotations

from comicpipe.classify import MANGA, WEBTOON, WESTERN
from comicpipe.detect.magi import MagiSegmenter
from comicpipe.detect.segmentation import Segmenter
from comicpipe.detect.webtoon import WebtoonSegmenter
from comicpipe.detect.western import KumikoSegmenter


def build_segmenter(lane: str, meta: dict[str, str]) -> Segmenter:
    """Map a classification lane to its segmenter. Manga uses the GPU Magi lane;
    a missing [gpu] extra surfaces as a per-book failure in process_book, not a
    crash."""
    if lane == WESTERN:
        return KumikoSegmenter(rtl=False)
    if lane == WEBTOON:
        return WebtoonSegmenter()
    if lane == MANGA:
        return MagiSegmenter()
    raise ValueError(f"unknown lane: {lane}")
