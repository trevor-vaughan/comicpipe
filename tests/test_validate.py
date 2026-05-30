import io
import json
import zipfile
from pathlib import Path

from PIL import Image

from comicpipe.validate import Finding, validate_book, validate_run


def _png(color=(255, 0, 0)):
    buf = io.BytesIO()
    Image.new("RGB", (100, 200), color).save(buf, format="PNG")
    return buf.getvalue()


def _frame(x0, y0, x1, y1):
    return f"{x0},{y0} {x1},{y0} {x1},{y1} {x0},{y1}"


def _acbf(frames_by_page, title="bk"):
    ns = "http://www.acbf.info/xml/text/1.1"
    pages = ""
    for img, frames in frames_by_page:
        fr = "".join(f'<frame points="{p}" />' for p in frames)
        pages += f'<page><image href="{img}" />{fr}</page>'
    return (
        f"<?xml version='1.0' encoding='UTF-8'?>"
        f'<ACBF xmlns="{ns}"><meta-data><book-info>'
        f"<book-title>{title}</book-title></book-info></meta-data>"
        f"<body>{pages}</body></ACBF>"
    ).encode()


def _good_book(root: Path, bid="bk") -> Path:
    d = root / bid
    d.mkdir(parents=True)
    manifest = {
        "book_id": bid, "lane": "western", "source_hash": "h",
        "pages": [{"image": "p1.png", "width": 100, "height": 200,
                   "panels": [{"points": [[0, 0], [100, 0], [100, 200], [0, 200]],
                               "order": 0, "confidence": 1.0, "provenance": "western"}]}],
    }
    (d / "manifest.json").write_text(json.dumps(manifest))
    (d / "p1.png").write_bytes(_png())
    (d / f"{bid}.acbf").write_bytes(_acbf([("p1.png", [_frame(0, 0, 100, 200)])], bid))
    with zipfile.ZipFile(d / f"{bid}.panels.cbz", "w") as zf:
        zf.writestr("0001.png", _png())
    with zipfile.ZipFile(d / f"{bid}.acbf.zip", "w") as zf:
        zf.writestr(f"{bid}.acbf", (d / f"{bid}.acbf").read_bytes())
        zf.writestr("p1.png", _png())
    return d


def _codes(findings, severity=None):
    return {f.code for f in findings if severity is None or f.severity == severity}


def test_valid_book_has_no_findings(tmp_path):
    assert validate_book(_good_book(tmp_path)) == []


def test_missing_page_image_reported(tmp_path):
    d = _good_book(tmp_path)
    (d / "p1.png").unlink()
    assert "image-missing" in _codes(validate_book(d), "error")


def test_panel_count_mismatch_reported(tmp_path):
    d = _good_book(tmp_path)
    with zipfile.ZipFile(d / "bk.panels.cbz", "w") as zf:
        zf.writestr("0001.png", _png())
        zf.writestr("0002.png", _png())  # one too many
    assert "panel-count-mismatch" in _codes(validate_book(d), "error")


def test_empty_page_reported(tmp_path):
    d = tmp_path / "bk"
    d.mkdir()
    manifest = {"book_id": "bk", "lane": "western", "source_hash": "h",
                "pages": [{"image": "p1.png", "width": 100, "height": 200, "panels": []}]}
    (d / "manifest.json").write_text(json.dumps(manifest))
    (d / "p1.png").write_bytes(_png())
    (d / "bk.acbf").write_bytes(_acbf([("p1.png", [_frame(0, 0, 100, 200)])]))
    with zipfile.ZipFile(d / "bk.panels.cbz", "w") as zf:
        pass
    assert "empty-page" in _codes(validate_book(d), "error")


def test_sliver_frame_is_warning_not_error(tmp_path):
    d = _good_book(tmp_path)
    (d / "bk.acbf").write_bytes(_acbf([("p1.png", [_frame(0, 0, 100, 9)])]))
    findings = validate_book(d)
    assert "frame-sliver" in _codes(findings, "warning")
    assert _codes(findings, "error") == set()


def test_malformed_acbf_reported(tmp_path):
    d = _good_book(tmp_path)
    (d / "bk.acbf").write_bytes(b"<ACBF><broken>")
    assert "acbf-malformed" in _codes(validate_book(d), "error")


def test_missing_acbf_zip_bundle_reported(tmp_path):
    d = _good_book(tmp_path)
    (d / "bk.acbf.zip").unlink()
    assert "acbf-zip-missing" in _codes(validate_book(d), "error")


def test_unreadable_acbf_does_not_raise(tmp_path):
    d = _good_book(tmp_path)
    # Replace the .acbf file with a directory: exists() is True but read_bytes() raises OSError.
    (d / "bk.acbf").unlink()
    (d / "bk.acbf").mkdir()
    findings = validate_book(d)  # must not raise
    assert "acbf-malformed" in _codes(findings, "error")


def test_validate_run_aggregates(tmp_path):
    _good_book(tmp_path, "alpha")
    bad = _good_book(tmp_path, "beta")
    (bad / "p1.png").unlink()
    findings = validate_run(tmp_path)
    assert {f.book_id for f in findings} == {"beta"}


def test_unreadable_manifest_reported_and_short_circuits(tmp_path):
    d = tmp_path / "bk"
    d.mkdir()
    (d / "manifest.json").write_text("{ not valid json")
    findings = validate_book(d)
    codes = _codes(findings, "error")
    # the corrupt manifest is reported and downstream checks are skipped entirely
    assert codes == {"manifest-unreadable"}


def test_missing_acbf_file_reported(tmp_path):
    d = _good_book(tmp_path)
    (d / "bk.acbf").unlink()
    assert "acbf-missing" in _codes(validate_book(d), "error")


def test_missing_cbz_reported(tmp_path):
    d = _good_book(tmp_path)
    (d / "bk.panels.cbz").unlink()
    assert "cbz-missing" in _codes(validate_book(d), "error")


def test_page_without_frame_reported(tmp_path):
    d = _good_book(tmp_path)
    (d / "bk.acbf").write_bytes(_acbf([("p1.png", [])]))  # image but no frames
    assert "page-no-frame" in _codes(validate_book(d), "error")


def test_degenerate_frame_reported(tmp_path):
    d = _good_book(tmp_path)
    # three collinear points => zero area
    (d / "bk.acbf").write_bytes(_acbf([("p1.png", ["0,0 100,0 200,0"])]))
    assert "frame-degenerate" in _codes(validate_book(d), "error")


def test_image_missing_from_bundle_reported(tmp_path):
    d = _good_book(tmp_path)
    # rebuild the bundle WITHOUT the referenced page image (acbf only)
    with zipfile.ZipFile(d / "bk.acbf.zip", "w") as zf:
        zf.writestr("bk.acbf", (d / "bk.acbf").read_bytes())
    findings = validate_book(d)
    assert any(f.code == "image-missing" and "acbf.zip" in f.message
               for f in findings if f.severity == "error")
