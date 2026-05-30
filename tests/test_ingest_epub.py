import io
import zipfile

import pytest
from PIL import Image

from comicpipe.ingest.epub import ingest_epub
from comicpipe.ingest.result import hash_file
from comicpipe.synthetic import make_page

CONTAINER = (
    b'<?xml version="1.0"?>'
    b'<container version="1.0" '
    b'xmlns="urn:oasis:names:tc:opendocument:xmlns:container">'
    b'<rootfiles><rootfile full-path="OEBPS/content.opf" '
    b'media-type="application/oebps-package+xml"/></rootfiles></container>'
)


def _png(color):
    buf = io.BytesIO()
    make_page([(0, 0, 10, 10)], [color], size=(20, 20)).save(buf, format="PNG")
    return buf.getvalue()


def _xhtml(img_rel):
    return (
        f'<?xml version="1.0"?><html xmlns="http://www.w3.org/1999/xhtml">'
        f'<body><img src="{img_rel}"/></body></html>'
    ).encode()


def _opf(manifest_items, spine_idrefs):
    items = "".join(
        f'<item id="{i}" href="{h}" media-type="{m}"/>' for i, h, m in manifest_items
    )
    spine = "".join(f'<itemref idref="{i}"/>' for i in spine_idrefs)
    return (
        '<?xml version="1.0"?>'
        '<package xmlns="http://www.idpf.org/2007/opf" version="3.0">'
        f"<manifest>{items}</manifest><spine>{spine}</spine></package>"
    ).encode()


def test_ingest_epub_extracts_pages_in_spine_order(tmp_path):
    """Reading order follows the OPF spine, not the image filenames. Image files
    are named so a filename sort would reverse the intended order; only the spine
    keeps red-before-blue-before-green."""
    epub = tmp_path / "book.epub"
    manifest = [
        ("p_red", "page-9.xhtml", "application/xhtml+xml"),
        ("p_blue", "page-5.xhtml", "application/xhtml+xml"),
        ("p_green", "page-1.xhtml", "application/xhtml+xml"),
        ("img_red", "images/c.png", "image/png"),
        ("img_blue", "images/b.png", "image/png"),
        ("img_green", "images/a.png", "image/png"),
    ]
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", _opf(manifest, ["p_red", "p_blue", "p_green"]))
        zf.writestr("OEBPS/page-9.xhtml", _xhtml("images/c.png"))
        zf.writestr("OEBPS/page-5.xhtml", _xhtml("images/b.png"))
        zf.writestr("OEBPS/page-1.xhtml", _xhtml("images/a.png"))
        zf.writestr("OEBPS/images/c.png", _png((255, 0, 0)))    # red
        zf.writestr("OEBPS/images/b.png", _png((0, 0, 255)))    # blue
        zf.writestr("OEBPS/images/a.png", _png((0, 255, 0)))    # green

    result = ingest_epub(epub, tmp_path / "work")

    assert [p.name for p in result.pages] == [
        "page_0001.png", "page_0002.png", "page_0003.png",
    ]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (255, 0, 0)  # spine[0] red
    assert Image.open(result.pages[1]).getpixel((5, 5)) == (0, 0, 255)  # spine[1] blue
    assert Image.open(result.pages[2]).getpixel((5, 5)) == (0, 255, 0)  # spine[2] green
    assert result.source_hash == hash_file(epub)


def test_ingest_epub_excludes_non_spine_images(tmp_path):
    """A cover image present in the manifest but not referenced by any spine page
    must not become a page."""
    epub = tmp_path / "book.epub"
    manifest = [
        ("cover_img", "images/cover.jpg", "image/jpeg"),  # decorative, not in spine
        ("p1", "p1.xhtml", "application/xhtml+xml"),
    ]
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", _opf(manifest, ["p1"]))
        zf.writestr("OEBPS/p1.xhtml", _xhtml("images/only.png"))
        zf.writestr("OEBPS/images/cover.jpg", _png((1, 2, 3)))
        zf.writestr("OEBPS/images/only.png", _png((9, 9, 9)))

    result = ingest_epub(epub, tmp_path / "work")

    assert [p.name for p in result.pages] == ["page_0001.png"]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (9, 9, 9)


def test_ingest_epub_spine_itemref_directly_to_image(tmp_path):
    """Some EPUBs put image items directly in the spine (no wrapping xhtml)."""
    epub = tmp_path / "book.epub"
    manifest = [("i1", "images/p.jpg", "image/jpeg")]
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", _opf(manifest, ["i1"]))
        zf.writestr("OEBPS/images/p.jpg", _png((7, 7, 7)))

    result = ingest_epub(epub, tmp_path / "work")

    assert [p.name for p in result.pages] == ["page_0001.jpg"]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (7, 7, 7)


def test_ingest_epub_resolves_relative_img_paths(tmp_path):
    """An xhtml in a subdir referencing ../images/x.png must resolve against the
    xhtml's own directory."""
    epub = tmp_path / "book.epub"
    manifest = [("p1", "text/p1.xhtml", "application/xhtml+xml")]
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", _opf(manifest, ["p1"]))
        zf.writestr("OEBPS/text/p1.xhtml", _xhtml("../images/x.png"))
        zf.writestr("OEBPS/images/x.png", _png((4, 5, 6)))

    result = ingest_epub(epub, tmp_path / "work")

    assert [p.name for p in result.pages] == ["page_0001.png"]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (4, 5, 6)


def test_ingest_epub_unquotes_percent_encoded_hrefs(tmp_path):
    """EPUB hrefs are URL-encoded: a filename with spaces appears as %20 in the
    xhtml src and must be unquoted to match the actual archive entry name."""
    epub = tmp_path / "book.epub"
    manifest = [("p1", "p1.xhtml", "application/xhtml+xml")]
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("META-INF/container.xml", CONTAINER)
        zf.writestr("OEBPS/content.opf", _opf(manifest, ["p1"]))
        zf.writestr("OEBPS/p1.xhtml", _xhtml("images/HBYLA%2001%20SCAN.png"))
        zf.writestr("OEBPS/images/HBYLA 01 SCAN.png", _png((8, 8, 8)))

    result = ingest_epub(epub, tmp_path / "work")

    assert [p.name for p in result.pages] == ["page_0001.png"]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (8, 8, 8)


def test_ingest_epub_missing_container_raises(tmp_path):
    epub = tmp_path / "book.epub"
    with zipfile.ZipFile(epub, "w") as zf:
        zf.writestr("OEBPS/content.opf", _opf([], []))
    with pytest.raises(ValueError):
        ingest_epub(epub, tmp_path / "work")
