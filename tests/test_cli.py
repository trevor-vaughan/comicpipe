import numpy as np
from PIL import Image

from comicpipe.cli import main


def _webtoon_book(parent, name):
    src = parent / name
    src.mkdir()
    arr = np.full((1000, 200, 3), 255, dtype=np.uint8)
    ramp = np.arange(200, dtype=np.uint8)
    for top, bottom in [(0, 300), (350, 650), (700, 1000)]:
        arr[top:bottom, :, 0] = ramp
        arr[top:bottom, :, 1] = 0
    Image.fromarray(arr).save(src / "01.png")


def test_cli_run_succeeds_and_emits(tmp_path, capsys):
    lib = tmp_path / "lib"
    lib.mkdir()
    _webtoon_book(lib, "book_a")
    code = main([
        "run", str(lib),
        "--work", str(tmp_path / "work"),
        "--out", str(tmp_path / "out"),
    ])
    assert code == 0
    out = capsys.readouterr().out
    assert "book_a" in out and "ok" in out
    assert (tmp_path / "out" / "book_a" / "book_a.acbf.zip").exists()


def test_cli_run_returns_nonzero_on_failure(tmp_path, capsys):
    lib = tmp_path / "lib"
    lib.mkdir()
    (lib / "broken.cbz").write_text("nope", encoding="utf-8")
    code = main(["run", str(lib), "--work", str(tmp_path / "w"), "--out", str(tmp_path / "o")])
    assert code == 1
