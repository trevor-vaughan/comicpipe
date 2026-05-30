import io
import zipfile

import pytest

from comicpipe.ingest import IngestResult, ingest
from comicpipe.synthetic import make_page


def test_ingest_dispatches_folder(tmp_path):
    src = tmp_path / "book"
    src.mkdir()
    make_page([(0, 0, 10, 10)], [(255, 0, 0)], size=(20, 20), path=src / "01.png")
    result = ingest(src, tmp_path / "work")
    assert isinstance(result, IngestResult)
    assert [p.name for p in result.pages] == ["page_0001.png"]


def test_ingest_dispatches_cbz(tmp_path):
    cbz = tmp_path / "book.cbz"
    buf = io.BytesIO()
    make_page([(0, 0, 10, 10)], [(255, 0, 0)], size=(20, 20)).save(buf, format="PNG")
    with zipfile.ZipFile(cbz, "w") as zf:
        zf.writestr("01.png", buf.getvalue())
    result = ingest(cbz, tmp_path / "work")
    assert [p.name for p in result.pages] == ["page_0001.png"]


def test_ingest_dispatches_epub(tmp_path):
    epub = tmp_path / "book.epub"
    buf = io.BytesIO()
    make_page([(0, 0, 10, 10)], [(255, 0, 0)], size=(20, 20)).save(buf, format="PNG")
    container = (
        b'<?xml version="1.0"?>'
        b'<container version="1.0" '
        b'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
        b'<rootfiles><rootfile full-path="content.opf" '
        b'media-type="application/oebps-package+xml"/></rootfiles></container>'
    )
    opf = (
        b'<?xml version="1.0"?>'
        b'<package xmlns="http://www.idpf.org/2007/opf" version="3.0"><manifest>'
        b'<item id="i1" href="p.png" media-type="image/png"/></manifest>'
        b'<spine><itemref idref="i1"/></spine></package>'
    )
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("META-INF/container.xml", container)
        zf.writestr("content.opf", opf)
        zf.writestr("p.png", buf.getvalue())
    result = ingest(epub, tmp_path / "work")
    assert [p.name for p in result.pages] == ["page_0001.png"]


def test_ingest_rejects_unsupported(tmp_path):
    bad = tmp_path / "book.xyz"
    bad.write_text("nope", encoding="utf-8")
    with pytest.raises(ValueError):
        ingest(bad, tmp_path / "work")
