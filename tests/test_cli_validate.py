import io
import json
import zipfile
from pathlib import Path

from PIL import Image

from comicpipe.cli import main


def _png():
    buf = io.BytesIO()
    Image.new("RGB", (100, 200), (255, 0, 0)).save(buf, format="PNG")
    return buf.getvalue()


def _good_book(out: Path, bid="bk"):
    d = out / bid
    d.mkdir(parents=True)
    ns = "http://www.acbf.info/xml/text/1.1"
    manifest = {"book_id": bid, "lane": "western", "source_hash": "h",
                "pages": [{"image": "p1.png", "width": 100, "height": 200,
                           "panels": [{"points": [[0, 0], [100, 0], [100, 200], [0, 200]],
                                       "order": 0, "confidence": 1.0, "provenance": "western"}]}]}
    (d / "manifest.json").write_text(json.dumps(manifest))
    (d / "p1.png").write_bytes(_png())
    (d / f"{bid}.acbf").write_bytes(
        (f"<?xml version='1.0'?><ACBF xmlns=\"{ns}\"><meta-data><book-info>"
         f"<book-title>{bid}</book-title></book-info></meta-data><body>"
         f'<page><image href="p1.png" /><frame points="0,0 100,0 100,200 0,200" />'
         f"</page></body></ACBF>").encode())
    with zipfile.ZipFile(d / f"{bid}.panels.cbz", "w") as zf:
        zf.writestr("0001.png", _png())
    with zipfile.ZipFile(d / f"{bid}.acbf.zip", "w") as zf:
        zf.writestr(f"{bid}.acbf", (d / f"{bid}.acbf").read_bytes())
        zf.writestr("p1.png", _png())


def test_validate_clean_returns_zero(tmp_path, capsys):
    _good_book(tmp_path)
    rc = main(["validate", str(tmp_path)])
    assert rc == 0


def test_validate_broken_returns_nonzero(tmp_path, capsys):
    _good_book(tmp_path)
    (tmp_path / "bk" / "p1.png").unlink()
    rc = main(["validate", str(tmp_path)])
    assert rc == 1
    assert "image-missing" in capsys.readouterr().out


def test_validate_warnings_only_returns_zero_llm(tmp_path, capsys):
    # A sliver frame is a WARNING, not an error: exit 0, and --mode llm reports
    # "0 errors" (warnings are suppressed in llm mode).
    _good_book(tmp_path)
    ns = "http://www.acbf.info/xml/text/1.1"
    (tmp_path / "bk" / "bk.acbf").write_bytes(
        (f"<?xml version='1.0'?><ACBF xmlns=\"{ns}\"><meta-data><book-info>"
         f"<book-title>bk</book-title></book-info></meta-data><body>"
         f'<page><image href="p1.png" /><frame points="0,0 100,0 100,9 0,9" />'
         f"</page></body></ACBF>").encode())
    rc = main(["validate", str(tmp_path), "--mode", "llm"])
    assert rc == 0
    assert capsys.readouterr().out.strip() == "validate: 0 errors"
