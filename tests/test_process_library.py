import numpy as np
from PIL import Image

from comicpipe.orchestrator import RunReport, process_library


def _webtoon_book(parent, name):
    src = parent / name
    src.mkdir()
    arr = np.full((1000, 200, 3), 255, dtype=np.uint8)
    ramp = np.arange(200, dtype=np.uint8)
    for top, bottom in [(0, 300), (350, 650), (700, 1000)]:
        arr[top:bottom, :, 0] = ramp
        arr[top:bottom, :, 1] = 0
    Image.fromarray(arr).save(src / "01.png")


def test_process_library_reports_every_book(tmp_path):
    lib = tmp_path / "lib"
    lib.mkdir()
    _webtoon_book(lib, "book_a")
    _webtoon_book(lib, "book_b")
    (lib / "broken.cbz").write_text("nope", encoding="utf-8")

    report = process_library(lib, tmp_path / "work", tmp_path / "out")

    assert isinstance(report, RunReport)
    assert len(report.results) == 3
    ids = {r.book_id for r in report.results}
    # file books are suffix-disambiguated: broken.cbz -> "broken_cbz"
    assert ids == {"book_a", "book_b", "broken_cbz"}
    statuses = {r.book_id: r.status for r in report.results}
    assert statuses["book_a"] == "ok"
    assert statuses["broken_cbz"] == "failed"
