import subprocess
from pathlib import Path

from comicpipe.detect import western


def test_kumiko_timeout_tags_failure(monkeypatch, tmp_path):
    page = tmp_path / "page_0001.png"
    page.write_bytes(b"x")

    def boom(*a, **k):
        raise subprocess.TimeoutExpired(cmd="kumiko", timeout=1.0)

    monkeypatch.setattr(western, "_run_kumiko_page", boom)
    segs = western.KumikoSegmenter().segment([page])
    assert segs[0].failure == "kumiko-timeout"
    assert segs[0].panels == []


def test_kumiko_crash_tags_failure(monkeypatch, tmp_path):
    page = tmp_path / "page_0001.png"
    page.write_bytes(b"x")

    def boom(*a, **k):
        raise subprocess.CalledProcessError(returncode=1, cmd="kumiko")

    monkeypatch.setattr(western, "_run_kumiko_page", boom)
    segs = western.KumikoSegmenter().segment([page])
    assert segs[0].failure == "kumiko-crash"


def test_clean_page_has_no_failure(monkeypatch, tmp_path):
    page = tmp_path / "page_0001.png"
    page.write_bytes(b"x")
    monkeypatch.setattr(
        western, "_run_kumiko_page",
        lambda *a, **k: {"size": [100, 200], "panels": [[0, 0, 100, 200]]},
    )
    segs = western.KumikoSegmenter().segment([page])
    assert segs[0].failure is None
