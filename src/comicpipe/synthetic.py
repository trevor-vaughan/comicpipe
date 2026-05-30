from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw


def make_page(
    panels: list[tuple[int, int, int, int]],
    colors: list[tuple[int, int, int]],
    size: tuple[int, int] = (800, 1200),
    path: Path | None = None,
) -> Image.Image:
    """Draw a white page with filled, black-outlined rectangular panels.

    panels: list of (x, y, w, h) bounding boxes.
    colors: fill color per panel (parallel to `panels`).
    Returns the PIL image; if `path` is given, also saves it there.

    Each panel occupies exactly w x h pixels (columns x..x+w-1, rows y..y+h-1),
    matching the half-open semantics of PIL Image.crop((x, y, x+w, y+h)) so a
    panel drawn here crops back to the identical pixel region.
    """
    if len(panels) != len(colors):
        raise ValueError("panels and colors must be the same length")
    img = Image.new("RGB", size, (255, 255, 255))
    draw = ImageDraw.Draw(img)
    for (x, y, w, h), color in zip(panels, colors):
        draw.rectangle([x, y, x + w - 1, y + h - 1], fill=color, outline=(0, 0, 0), width=3)
    if path is not None:
        img.save(path)
    return img
