from __future__ import annotations

import io
import zipfile
from pathlib import Path

from PIL import Image

from comicpipe.manifest import Manifest


def emit_cbz(manifest: Manifest, pages_dir: Path, out_path: Path) -> None:
    """Write a CBZ where each archive entry is one panel crop, in reading order.

    Pages follow manifest order; panels within a page are ordered by Panel.order.
    Entries use a continuous, zero-padded index (0001.png, ...) whose width is
    derived from the total panel count, so lexicographic filename sort in any
    reader matches reading order even for books with more than 9999 panels.
    """
    total = sum(len(page.panels) for page in manifest.pages)
    width = max(4, len(str(total)))
    index = 0
    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as zf:
        for page in manifest.pages:
            with Image.open(pages_dir / page.image) as src:
                for panel in sorted(page.panels, key=lambda p: p.order):
                    x, y, w, h = panel.bbox
                    crop = src.crop((x, y, x + w, y + h))
                    index += 1
                    buf = io.BytesIO()
                    crop.save(buf, format="PNG")
                    zf.writestr(f"{index:0{width}d}.png", buf.getvalue())
