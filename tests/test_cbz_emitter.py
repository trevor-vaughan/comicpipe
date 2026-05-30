import io
import zipfile

from PIL import Image

from comicpipe.emitters.cbz import emit_cbz
from comicpipe.manifest import Manifest, Page, Panel
from comicpipe.synthetic import make_page


def test_emit_cbz_one_entry_per_panel_in_reading_order(tmp_path):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    # Top panel red, bottom panel blue.
    make_page(
        panels=[(0, 0, 100, 100), (0, 200, 100, 100)],
        colors=[(255, 0, 0), (0, 0, 255)],
        size=(100, 300),
        path=pages_dir / "p001.png",
    )
    # Panels listed in REVERSE reading order (order=1 red first, order=0 blue
    # second) so that sorting by Panel.order must reorder them: blue must emit
    # first. A naive list-order emit would fail this.
    manifest = Manifest(
        book_id="b",
        lane="western",
        source_hash="x",
        pages=[
            Page(
                image="p001.png",
                width=100,
                height=300,
                panels=[
                    Panel(points=[[0, 0], [100, 0], [100, 100], [0, 100]],
                          order=1, confidence=1.0, provenance="manual"),    # red
                    Panel(points=[[0, 200], [100, 200], [100, 300], [0, 300]],
                          order=0, confidence=1.0, provenance="manual"),    # blue
                ],
            )
        ],
    )
    out = tmp_path / "book.panels.cbz"

    emit_cbz(manifest, pages_dir, out)

    with zipfile.ZipFile(out) as zf:
        assert zf.namelist() == ["0001.png", "0002.png"]
        first = Image.open(io.BytesIO(zf.read("0001.png")))
        second = Image.open(io.BytesIO(zf.read("0002.png")))
        assert first.size == (100, 100)
        assert first.getpixel((50, 50)) == (0, 0, 255)   # blue emitted first (order=0)
        assert second.getpixel((50, 50)) == (255, 0, 0)  # red second (order=1)


def test_emit_cbz_index_is_continuous_across_pages(tmp_path):
    pages_dir = tmp_path / "pages"
    pages_dir.mkdir()
    make_page(
        panels=[(0, 0, 50, 50), (0, 60, 50, 50)],
        colors=[(255, 0, 0), (0, 0, 255)],
        size=(50, 120),
        path=pages_dir / "p001.png",
    )
    make_page(
        panels=[(0, 0, 50, 50)],
        colors=[(0, 255, 0)],
        size=(50, 50),
        path=pages_dir / "p002.png",
    )
    manifest = Manifest(
        book_id="b",
        lane="western",
        source_hash="x",
        pages=[
            Page(image="p001.png", width=50, height=120, panels=[
                Panel(points=[[0, 0], [50, 0], [50, 50], [0, 50]],
                      order=0, confidence=1.0, provenance="manual"),
                Panel(points=[[0, 60], [50, 60], [50, 110], [0, 110]],
                      order=1, confidence=1.0, provenance="manual"),
            ]),
            Page(image="p002.png", width=50, height=50, panels=[
                Panel(points=[[0, 0], [50, 0], [50, 50], [0, 50]],
                      order=0, confidence=1.0, provenance="manual"),
            ]),
        ],
    )
    out = tmp_path / "book.panels.cbz"

    emit_cbz(manifest, pages_dir, out)

    with zipfile.ZipFile(out) as zf:
        assert zf.namelist() == ["0001.png", "0002.png", "0003.png"]
        third = Image.open(io.BytesIO(zf.read("0003.png")))
        # Page 2's green panel is entry 3 (index did NOT reset to 1 on the new page).
        assert third.getpixel((25, 25)) == (0, 255, 0)
