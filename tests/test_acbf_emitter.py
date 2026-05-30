import zipfile

import pytest

from comicpipe.emitters.acbf import ACBF_NS, build_acbf_xml, emit_acbf
from comicpipe.manifest import Manifest, Page, Panel
from comicpipe.synthetic import make_page


def _two_panel_manifest():
    # Panels listed in REVERSE reading order (order=1 first) so emission sorted
    # by Panel.order must actually reorder them for the assertions to hold.
    return Manifest(
        book_id="bk",
        lane="western",
        source_hash="x",
        pages=[
            Page(
                image="p001.png",
                width=100,
                height=300,
                panels=[
                    Panel(points=[[0, 0], [100, 0], [100, 100], [0, 100]],
                          order=1, confidence=1.0, provenance="manual"),
                    Panel(points=[[0, 200], [100, 200], [100, 300], [0, 300]],
                          order=0, confidence=1.0, provenance="manual"),
                ],
            )
        ],
    )


def test_acbf_frames_emitted_in_reading_order():
    tree = build_acbf_xml(_two_panel_manifest())
    frames = tree.getroot().findall(".//a:frame", {"a": ACBF_NS})
    assert [f.get("points") for f in frames] == [
        "0,200 100,200 100,300 0,300",  # order=0 first (despite being listed second)
        "0,0 100,0 100,100 0,100",      # order=1 second
    ]


def test_emit_acbf_bundle_contains_acbf_and_referenced_image(tmp_path):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    make_page([(0, 0, 100, 100)], [(255, 0, 0)], size=(100, 300),
              path=pages_dir / "p001.png")
    out_dir = tmp_path / "out"

    zip_path = emit_acbf(_two_panel_manifest(), pages_dir, out_dir)

    with zipfile.ZipFile(zip_path) as zf:
        names = set(zf.namelist())
    assert "bk.acbf" in names
    assert "p001.png" in names


def test_emit_acbf_rejects_unsafe_book_id(tmp_path):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    make_page([(0, 0, 10, 10)], [(255, 0, 0)], size=(20, 20),
              path=pages_dir / "p001.png")
    manifest = _two_panel_manifest()
    manifest.book_id = "../evil"
    with pytest.raises(ValueError):
        emit_acbf(manifest, pages_dir, tmp_path / "out")


def _q(tag):
    return f"{{{ACBF_NS}}}{tag}"


def _manifest_with(metadata):
    page = Page(image="p1.png", width=100, height=200,
                panels=[Panel(points=[[0, 0], [100, 0], [100, 200], [0, 200]],
                              order=0, confidence=1.0, provenance="western")])
    return Manifest(book_id="bk", lane="western", source_hash="h",
                    pages=[page], metadata=metadata)


def test_acbf_book_info_populated_from_metadata():
    m = _manifest_with({
        "title": "The Adventure", "series": "Heroes", "number": "3",
        "writer": "Jane Doe", "penciller": "John Roe, Amy Poe",
        "inker": "Ink Smith", "colorist": "Col Jones",
        "summary": "A tale.", "genre": "Action", "language": "en",
    })
    bi = build_acbf_xml(m).getroot().find(f".//{_q('book-info')}")
    authors = bi.findall(_q("author"))
    assert [(a.get("activity"), a.find(_q("nickname")).text) for a in authors] == [
        ("Writer", "Jane Doe"), ("Penciller", "John Roe"), ("Penciller", "Amy Poe"),
        ("Inker", "Ink Smith"), ("Colorist", "Col Jones"),
    ]
    assert bi.find(_q("book-title")).text == "The Adventure"
    assert bi.find(_q("genre")).text == "Action"
    assert bi.find(f"{_q('annotation')}/{_q('p')}").text == "A tale."
    assert bi.find(f"{_q('languages')}/{_q('text-layer')}").get("lang") == "en"
    seq = bi.find(_q("sequence"))
    assert (seq.get("title"), seq.text) == ("Heroes", "3")


def test_acbf_book_info_minimal_without_metadata():
    bi = build_acbf_xml(_manifest_with({})).getroot().find(f".//{_q('book-info')}")
    assert [c.tag for c in bi] == [_q("book-title")]
    assert bi.find(_q("book-title")).text == "bk"


def test_emit_acbf_rejects_duplicate_page_images(tmp_path):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    make_page([(0, 0, 10, 10)], [(255, 0, 0)], size=(20, 20),
              path=pages_dir / "p001.png")
    panel = Panel(points=[[0, 0], [10, 0], [10, 10], [0, 10]],
                  order=0, confidence=1.0, provenance="manual")
    manifest = Manifest(
        book_id="bk",
        lane="western",
        source_hash="x",
        pages=[
            Page(image="p001.png", width=20, height=20, panels=[panel]),
            Page(image="p001.png", width=20, height=20, panels=[panel]),
        ],
    )
    with pytest.raises(ValueError):
        emit_acbf(manifest, pages_dir, tmp_path / "out")
