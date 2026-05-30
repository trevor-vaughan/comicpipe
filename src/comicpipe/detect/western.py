from __future__ import annotations

import json
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation
from comicpipe.detect.vendor import kumiko_cli


def _run_kumiko_page(page: Path, rtl: bool, timeout: float) -> dict[str, Any]:
    """Run the vendored Kumiko CLI on a single page, returning its JSON object.
    Per-page (rather than whole-directory) invocation isolates Kumiko's own
    failures — it has bugs that abort on, or hang on, specific pages — so the
    caller can let one bad page degrade to no panels instead of failing the whole
    book. Raises subprocess.CalledProcessError if Kumiko exits non-zero, or
    subprocess.TimeoutExpired if it exceeds `timeout` seconds (a hang)."""
    with tempfile.NamedTemporaryFile("r", suffix=".json", delete=False) as out:
        out_path = Path(out.name)
    cmd = [sys.executable, str(kumiko_cli()), "-i", str(page), "-o", str(out_path)]
    if rtl:
        cmd.append("--rtl")
    try:
        subprocess.run(cmd, check=True, capture_output=True, timeout=timeout)
        data = json.loads(out_path.read_text())
    finally:
        out_path.unlink(missing_ok=True)
    # Kumiko emits a list (one entry for a single image); take the first object.
    obj = data[0] if isinstance(data, list) else data
    return dict(obj)


def _confidence(panels: list[list[int]], width: int, height: int) -> float:
    """Clean pages cover most of the page across several panels. A single panel
    covering ~the whole page is a likely merge failure (low confidence)."""
    if not panels:
        return 0.0
    page_area = max(1, width * height)
    covered = sum(w * h for _, _, w, h in panels) / page_area
    if len(panels) == 1 and covered > 0.9:
        return 0.3
    if covered < 0.4:
        return 0.5
    return min(1.0, 0.6 + covered * 0.4)


class KumikoSegmenter:
    def __init__(self, rtl: bool = False, page_timeout: float = 120.0) -> None:
        self._rtl = rtl
        self._page_timeout = page_timeout

    def segment(self, pages: list[Path]) -> list[PageSegmentation]:
        if not pages:
            return []
        results: list[PageSegmentation] = []
        for page in pages:
            try:
                obj = _run_kumiko_page(page, self._rtl, self._page_timeout)
            except subprocess.TimeoutExpired:
                # Kumiko hung on this page (skewed borders loop for hours); the
                # timeout is the only bound. Degrade to no panels, tag it.
                results.append(PageSegmentation(page.name, 0, 0, [], 0.0,
                                                failure="kumiko-timeout"))
                continue
            except subprocess.CalledProcessError:
                # Kumiko crashed on this page (its own bug). Degrade, tag it.
                results.append(PageSegmentation(page.name, 0, 0, [], 0.0,
                                                failure="kumiko-crash"))
                continue
            w, h = obj["size"]
            boxes: list[list[int]] = obj["panels"]
            panels = [
                DetectedPanel(
                    points=[[x, y], [x + bw, y], [x + bw, y + bh], [x, y + bh]],
                    order=i,
                )
                for i, (x, y, bw, bh) in enumerate(boxes)
            ]
            results.append(
                PageSegmentation(page.name, w, h, panels, _confidence(boxes, w, h))
            )
        return results
