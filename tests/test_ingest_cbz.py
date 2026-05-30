import io
import zipfile

from PIL import Image

from comicpipe.ingest.cbz import ingest_cbz
from comicpipe.ingest.result import hash_file
from comicpipe.synthetic import make_page


def _png_bytes(color):
    buf = io.BytesIO()
    make_page([(0, 0, 10, 10)], [color], size=(20, 20)).save(buf, format="PNG")
    return buf.getvalue()


def test_ingest_cbz_sorts_normalizes_and_reads_comicinfo(tmp_path):
    cbz = tmp_path / "book.cbz"
    with zipfile.ZipFile(cbz, "w") as zf:
        # Ragged numbering + out of order; non-image; ComicInfo.
        zf.writestr("10.png", _png_bytes((0, 255, 0)))   # green - must be LAST
        zf.writestr("2.png", _png_bytes((0, 0, 255)))    # blue
        zf.writestr("1.png", _png_bytes((255, 0, 0)))    # red - first
        zf.writestr("readme.txt", b"ignore")
        zf.writestr(
            "ComicInfo.xml",
            b"<ComicInfo><Manga>YesAndRightToLeft</Manga>"
            b"<LanguageISO>ja</LanguageISO></ComicInfo>",
        )

    result = ingest_cbz(cbz, tmp_path / "work")

    assert [p.name for p in result.pages] == [
        "page_0001.png", "page_0002.png", "page_0003.png",
    ]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (255, 0, 0)  # 1.png
    assert Image.open(result.pages[1]).getpixel((5, 5)) == (0, 0, 255)  # 2.png
    assert Image.open(result.pages[2]).getpixel((5, 5)) == (0, 255, 0)  # 10.png last
    assert result.meta == {"manga": "YesAndRightToLeft", "language": "ja"}
    assert result.source_hash == hash_file(cbz)


def test_ingest_cbz_skips_macos_appledouble_entries(tmp_path):
    # CBZ zipped on macOS carries __MACOSX/._* AppleDouble sidecars that share
    # the page's .jpg/.png suffix but are not images. They must be skipped, not
    # extracted as pages.
    cbz = tmp_path / "book.cbz"
    with zipfile.ZipFile(cbz, "w") as zf:
        zf.writestr("DW_001.png", _png_bytes((255, 0, 0)))
        zf.writestr("__MACOSX/._DW_001.png", b"\x00\x05\x16\x07not-an-image")
        zf.writestr("DW_002.png", _png_bytes((0, 0, 255)))
        zf.writestr("__MACOSX/._DW_002.png", b"\x00\x05\x16\x07not-an-image")

    result = ingest_cbz(cbz, tmp_path / "work")

    assert [p.name for p in result.pages] == ["page_0001.png", "page_0002.png"]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (255, 0, 0)  # DW_001
    assert Image.open(result.pages[1]).getpixel((5, 5)) == (0, 0, 255)  # DW_002


def test_ingest_cbz_without_comicinfo_has_empty_meta(tmp_path):
    cbz = tmp_path / "book.cbz"
    with zipfile.ZipFile(cbz, "w") as zf:
        zf.writestr("1.png", _png_bytes((255, 0, 0)))
    result = ingest_cbz(cbz, tmp_path / "work")
    assert result.meta == {}
    assert [p.name for p in result.pages] == ["page_0001.png"]


def test_ingest_cbz_extracts_full_comicinfo_metadata(tmp_path):
    cbz = tmp_path / "book.cbz"
    with zipfile.ZipFile(cbz, "w") as zf:
        zf.writestr("1.png", _png_bytes((255, 0, 0)))
        zf.writestr(
            "ComicInfo.xml",
            b"<ComicInfo>"
            b"<Title>The Adventure</Title><Series>Heroes</Series><Number>3</Number>"
            b"<Writer>Jane Doe</Writer><Penciller>John Roe, Amy Poe</Penciller>"
            b"<Inker>Ink Smith</Inker><Colorist>Col Jones</Colorist>"
            b"<Summary>A tale.</Summary><Genre>Action</Genre>"
            b"<LanguageISO>en</LanguageISO><Manga>No</Manga>"
            b"</ComicInfo>",
        )
    result = ingest_cbz(cbz, tmp_path / "work")
    assert result.meta == {
        "title": "The Adventure", "series": "Heroes", "number": "3",
        "writer": "Jane Doe", "penciller": "John Roe, Amy Poe",
        "inker": "Ink Smith", "colorist": "Col Jones",
        "summary": "A tale.", "genre": "Action",
        "language": "en", "manga": "No",
    }
