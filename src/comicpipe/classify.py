from __future__ import annotations

from statistics import median

from PIL import Image

from comicpipe.ingest.result import IngestResult

WESTERN = "western"
MANGA = "manga"
WEBTOON = "webtoon"

_WEBTOON_RATIO = 2.5  # height/width at/above this => vertical strip
_SAMPLE = 5           # pages sampled for the aspect-ratio vote


def classify(result: IngestResult) -> str:
    """Pick a detection lane. Webtoon wins on tall aspect ratio; otherwise manga
    if metadata says so; otherwise western."""
    ratios: list[float] = []
    for page in result.pages[:_SAMPLE]:
        with Image.open(page) as im:
            w, h = im.size
        if w:
            ratios.append(h / w)
    if ratios and median(ratios) >= _WEBTOON_RATIO:
        return WEBTOON

    manga = result.meta.get("manga", "").strip().lower()
    language = result.meta.get("language", "").strip().lower()
    if manga.startswith("yes") or language in ("ja", "jp", "jpn", "japanese"):
        return MANGA
    return WESTERN
