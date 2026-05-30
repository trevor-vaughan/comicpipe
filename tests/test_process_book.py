import zipfile

import numpy as np
from PIL import Image

from comicpipe.manifest import Manifest
from comicpipe.orchestrator.run import book_id, process_book, source_hash


def _webtoon_folder(tmp_path, name="strip"):
    src = tmp_path / name
    src.mkdir()
    arr = np.full((1000, 200, 3), 255, dtype=np.uint8)
    ramp = np.arange(200, dtype=np.uint8)
    for top, bottom in [(0, 300), (350, 650), (700, 1000)]:
        arr[top:bottom, :, 0] = ramp
        arr[top:bottom, :, 1] = 0
    Image.fromarray(arr).save(src / "01.png")
    return src


def test_process_book_webtoon_end_to_end(tmp_path):
    src = _webtoon_folder(tmp_path)
    work = tmp_path / "work"
    out = tmp_path / "out"

    result = process_book(src, work, out, threshold=0.6)

    assert result.status == "ok"
    assert result.book_id == "strip"
    manifest_path = out / "strip" / "manifest.json"
    assert manifest_path.exists()
    m = Manifest.load(manifest_path)
    assert m.lane == "webtoon"
    assert len(m.pages[0].panels) == 3
    assert (out / "strip" / "strip.panels.cbz").exists()
    assert (out / "strip" / "strip.acbf.zip").exists()
    with zipfile.ZipFile(out / "strip" / "strip.panels.cbz") as zf:
        assert len(zf.namelist()) == 3
    # the run report's per-book provenance breakdown is populated from the manifest
    assert result.provenance == {"webtoon": 3}
    assert result.detector_failures == {}


def test_process_book_resumes_on_unchanged_source(tmp_path):
    src = _webtoon_folder(tmp_path)
    work = tmp_path / "work"
    out = tmp_path / "out"
    process_book(src, work, out)
    result = process_book(src, work, out)
    assert result.status == "ok"
    assert result.reason == "cached"


def test_process_book_isolates_failure(tmp_path):
    bad = tmp_path / "broken.cbz"
    bad.write_text("not a zip", encoding="utf-8")
    result = process_book(bad, tmp_path / "work", tmp_path / "out")
    assert result.status == "failed"
    assert result.reason


def test_source_hash_changes_with_content(tmp_path):
    a = tmp_path / "a.txt"
    a.write_text("one", encoding="utf-8")
    h1 = source_hash(a)
    a.write_text("two different", encoding="utf-8")
    assert source_hash(a) != h1


def test_book_id_disambiguates_dir_and_file_formats(tmp_path):
    """A directory `x`, `x.cbz`, and `x.pdf` in one library must get distinct
    book ids so their output dirs do not collide. Directories keep their plain
    name; files are disambiguated by suffix."""
    d = tmp_path / "x"
    d.mkdir()
    cbz = tmp_path / "x.cbz"
    cbz.write_text("", encoding="utf-8")
    pdf = tmp_path / "x.pdf"
    pdf.write_text("", encoding="utf-8")

    ids = {book_id(d), book_id(cbz), book_id(pdf)}
    assert len(ids) == 3  # no collisions
    assert book_id(d) == "x"  # directory keeps its plain name


def test_process_book_manga_processes_via_injected_segmenter(tmp_path, monkeypatch):
    from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation

    src = tmp_path / "vol1"
    src.mkdir()
    # a plain (non-tall) page so classification would be western; we force manga
    arr = np.full((900, 600, 3), 255, dtype=np.uint8)
    arr[50:400, 50:550] = (180, 40, 40)
    Image.fromarray(arr).save(src / "01.png")

    class _FakeSeg:
        def segment(self, pages):
            # real segmenters key the manifest page off the ingested filename
            return [
                PageSegmentation(
                    pages[0].name, 600, 900,
                    [DetectedPanel([[0, 0], [600, 0], [600, 400], [0, 400]], 0)],
                    1.0,
                )
            ]

    import comicpipe.orchestrator.run as run_mod

    monkeypatch.setattr(run_mod, "build_segmenter", lambda lane, meta: _FakeSeg())

    result = process_book(src, tmp_path / "work", tmp_path / "out", lane_override="manga")

    assert result.status == "ok"
    m = Manifest.load(tmp_path / "out" / "vol1" / "manifest.json")
    assert m.lane == "manga"
    assert len(m.pages[0].panels) == 1
    assert (tmp_path / "out" / "vol1" / "vol1.panels.cbz").exists()


def test_process_book_western_collapses_non_panel_page(tmp_path, monkeypatch):
    """A Western book whose detector returns a low-quality page (and whose Magi
    fallback finds nothing) emits a full-page frame rather than junk panels."""
    from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation
    import comicpipe.orchestrator.run as run_mod

    src = tmp_path / "title"
    src.mkdir()
    arr = np.full((1500, 1000, 3), 0, dtype=np.uint8)
    arr[700:760, 400:600] = 255  # a little decorative mark
    Image.fromarray(arr).save(src / "01.png")

    class _LowKumiko:
        def segment(self, pages):
            p = DetectedPanel(points=[[10, 10], [60, 10], [60, 60], [10, 60]], order=0)
            return [PageSegmentation(pages[0].name, 1000, 1500, [p], 0.3)]

    class _EmptyMagi:
        def detect_page(self, page):
            return PageSegmentation(page.name, 1000, 1500, [], 0.0)
        def segment(self, pages):  # unused here
            return []

    monkeypatch.setattr(run_mod, "build_segmenter", lambda lane, meta: _LowKumiko())
    monkeypatch.setattr(run_mod, "_western_magi_detector", lambda: _EmptyMagi())

    result = process_book(src, tmp_path / "work", tmp_path / "out",
                          threshold=0.6, lane_override="western")
    assert result.status == "ok"
    m = Manifest.load(tmp_path / "out" / "title" / "manifest.json")
    pg = m.pages[0]
    assert len(pg.panels) == 1
    assert pg.panels[0].provenance == "full-page"


def test_process_book_propagates_detector_failure_and_magi_provenance(tmp_path, monkeypatch):
    """End-to-end: a Kumiko page that timed out is tagged, Magi rescues it with a
    real grid, and BOTH the magi-western provenance and the kumiko-timeout
    failure surface on the BookResult (the run report reads these)."""
    from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation
    import comicpipe.orchestrator.run as run_mod

    src = tmp_path / "book"
    src.mkdir()
    arr = np.full((1500, 1000, 3), 255, dtype=np.uint8)
    arr[20:1480, 20:980] = (60, 60, 60)
    Image.fromarray(arr).save(src / "01.png")

    class _TimedOutKumiko:
        def segment(self, pages):
            return [PageSegmentation(pages[0].name, 0, 0, [], 0.0,
                                     failure="kumiko-timeout")]

    class _GridMagi:
        def detect_page(self, page):
            # a clean two-panel grid (high coverage) -> accepted as magi-western
            return PageSegmentation(page.name, 1000, 1500, [
                DetectedPanel([[0, 0], [1000, 0], [1000, 700], [0, 700]], 0),
                DetectedPanel([[0, 750], [1000, 750], [1000, 1500], [0, 1500]], 1),
            ], 0.0)

    monkeypatch.setattr(run_mod, "build_segmenter", lambda lane, meta: _TimedOutKumiko())
    monkeypatch.setattr(run_mod, "_western_magi_detector", lambda: _GridMagi())

    result = process_book(src, tmp_path / "work", tmp_path / "out",
                          threshold=0.6, lane_override="western")
    assert result.status == "ok"
    assert result.provenance == {"magi-western": 2}
    assert result.detector_failures == {"page_0001.png": "kumiko-timeout"}
