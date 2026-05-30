import subprocess

from comicpipe.detect import western
from comicpipe.detect.western import KumikoSegmenter


def test_western_parses_kumiko_json_into_ordered_panels(tmp_path, monkeypatch):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    (pages_dir / "page_0001.png").write_bytes(b"fake")
    kumiko_out = {
        "filename": str(pages_dir / "page_0001.png"),
        "size": [1000, 1500],
        "panels": [[0, 0, 1000, 700], [0, 750, 480, 700], [520, 750, 480, 700]],
    }
    monkeypatch.setattr(western, "_run_kumiko_page", lambda page, _rtl, _timeout: kumiko_out)
    segs = KumikoSegmenter().segment([pages_dir / "page_0001.png"])

    assert len(segs) == 1
    seg = segs[0]
    assert seg.image == "page_0001.png"
    assert (seg.width, seg.height) == (1000, 1500)
    assert [p.order for p in seg.panels] == [0, 1, 2]
    assert seg.panels[0].points == [[0, 0], [1000, 0], [1000, 700], [0, 700]]
    assert seg.confidence > 0.5


def test_western_low_confidence_when_single_giant_panel(tmp_path, monkeypatch):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    (pages_dir / "page_0001.png").write_bytes(b"fake")
    kumiko_out = {
        "filename": "page_0001.png",
        "size": [1000, 1500],
        "panels": [[0, 0, 1000, 1500]],
    }
    monkeypatch.setattr(western, "_run_kumiko_page", lambda page, _rtl, _timeout: kumiko_out)
    seg = KumikoSegmenter().segment([pages_dir / "page_0001.png"])[0]
    assert seg.confidence < 0.5


def test_western_isolates_a_page_whose_kumiko_run_crashes(tmp_path, monkeypatch):
    """Kumiko has bugs that crash on specific pages (e.g. merge_panels). Running
    per page means one crash degrades that page to no panels instead of failing
    the whole book; other pages still segment normally."""
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    for n in ("page_0001.png", "page_0002.png", "page_0003.png"):
        (pages_dir / n).write_bytes(b"fake")

    def fake_run(page, _rtl, _timeout):
        if page.name == "page_0002.png":
            raise subprocess.CalledProcessError(1, ["kumiko"])
        return {"filename": page.name, "size": [800, 1200],
                "panels": [[0, 0, 400, 600], [400, 0, 400, 600]]}

    monkeypatch.setattr(western, "_run_kumiko_page", fake_run)
    segs = KumikoSegmenter().segment([pages_dir / n for n in
                                      ("page_0001.png", "page_0002.png", "page_0003.png")])

    assert [s.image for s in segs] == ["page_0001.png", "page_0002.png", "page_0003.png"]
    assert len(segs[0].panels) == 2 and segs[0].confidence > 0.0
    assert segs[1].panels == [] and segs[1].confidence == 0.0  # crashed page degraded
    assert len(segs[2].panels) == 2 and segs[2].confidence > 0.0  # later page unaffected


def test_western_isolates_a_page_whose_kumiko_run_hangs(tmp_path, monkeypatch):
    """Kumiko can hang (not crash) on pathological layouts — e.g. skewed/diagonal
    panel borders burned 2.5h of CPU on one I Kill Giants page. A per-page timeout
    must degrade that page to no panels rather than wedge the whole book."""
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    for n in ("page_0001.png", "page_0002.png"):
        (pages_dir / n).write_bytes(b"fake")

    def fake_run(page, _rtl, _timeout):
        if page.name == "page_0001.png":
            raise subprocess.TimeoutExpired(["kumiko"], 120)
        return {"filename": page.name, "size": [800, 1200],
                "panels": [[0, 0, 400, 600], [400, 0, 400, 600]]}

    monkeypatch.setattr(western, "_run_kumiko_page", fake_run)
    segs = KumikoSegmenter().segment(
        [pages_dir / "page_0001.png", pages_dir / "page_0002.png"]
    )

    assert segs[0].panels == [] and segs[0].confidence == 0.0  # hung page degraded
    assert len(segs[1].panels) == 2 and segs[1].confidence > 0.0  # next page fine


def test_western_empty_pages_returns_empty():
    assert KumikoSegmenter().segment([]) == []
