from PIL import Image

from comicpipe.ingest.pdf import ingest_pdf
from comicpipe.ingest.result import hash_file


def test_ingest_pdf_renders_each_page(tmp_path):
    # Build a real 2-page PDF with Pillow (red page, then blue page).
    red = Image.new("RGB", (120, 160), (255, 0, 0))
    blue = Image.new("RGB", (120, 160), (0, 0, 255))
    pdf_path = tmp_path / "book.pdf"
    red.save(pdf_path, save_all=True, append_images=[blue])

    result = ingest_pdf(pdf_path, tmp_path / "work")

    assert [p.name for p in result.pages] == ["page_0001.png", "page_0002.png"]
    # pypdfium2 renders solid colors with up to 1-LSB quantization; use >= 250
    # to distinguish the dominant channel rather than requiring exact 255.
    p0 = Image.open(result.pages[0]).getpixel((60, 80))
    assert p0[0] >= 250 and p0[1] == 0 and p0[2] == 0  # red page
    p1 = Image.open(result.pages[1]).getpixel((60, 80))
    assert p1[0] == 0 and p1[1] == 0 and p1[2] >= 250  # blue page
    assert result.source_hash == hash_file(pdf_path)
