import pytest
from PIL import Image

from comicpipe.synthetic import make_page


def test_make_page_fills_panels_and_background():
    img = make_page(panels=[(10, 10, 100, 100)], colors=[(255, 0, 0)])
    assert img.size == (800, 1200)
    assert img.getpixel((60, 60)) == (255, 0, 0)        # interior fill
    assert img.getpixel((10, 60)) == (0, 0, 0)          # left outline column
    assert img.getpixel((400, 600)) == (255, 255, 255)  # background


def test_make_page_draws_exactly_w_by_h_no_overdraw():
    # Regression guard for inclusive-vs-half-open off-by-one. A panel at
    # (5,5,90,90) must paint columns/rows 5..94 ONLY. The column at x+w (95)
    # and row at y+h (95) are exactly what a buggy inclusive rectangle would
    # overdraw, so they must remain background.
    img = make_page(panels=[(5, 5, 90, 90)], colors=[(255, 0, 0)], size=(200, 200))
    assert img.getpixel((50, 50)) == (255, 0, 0)        # interior fill
    assert img.getpixel((94, 50)) == (0, 0, 0)          # right outline column (x+w-1)
    assert img.getpixel((95, 50)) == (255, 255, 255)    # x+w: must NOT be overdrawn
    assert img.getpixel((50, 95)) == (255, 255, 255)    # y+h: must NOT be overdrawn


def test_make_page_crops_back_to_exact_w_by_h():
    # Half-open crop of the drawn box yields exactly w x h with fill interior.
    img = make_page(panels=[(5, 5, 90, 90)], colors=[(255, 0, 0)], size=(200, 200))
    crop = img.crop((5, 5, 95, 95))  # half-open -> 90 x 90
    assert crop.size == (90, 90)
    assert crop.getpixel((45, 45)) == (255, 0, 0)


def test_make_page_rejects_mismatched_lengths():
    with pytest.raises(ValueError):
        make_page(panels=[(0, 0, 10, 10)], colors=[])


def test_make_page_saves_to_path(tmp_path):
    out = tmp_path / "page.png"
    make_page(panels=[(0, 0, 50, 50)], colors=[(0, 255, 0)], size=(100, 100), path=out)
    assert out.exists()
    assert Image.open(out).size == (100, 100)
