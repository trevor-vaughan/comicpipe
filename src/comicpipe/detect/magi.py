from __future__ import annotations

from pathlib import Path
from typing import Any, Protocol

import numpy as np
from PIL import Image

from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation

_MODEL_NAME = "ragavsachdeva/magi"


class _MagiModel(Protocol):
    def predict_detections_and_associations(
        self, images: list[np.ndarray]
    ) -> list[dict[str, Any]]: ...


def _load_model() -> _MagiModel:
    """Load Magi v1 onto the GPU. transformers (and torch, in _infer) are
    imported lazily so the module stays importable without the [gpu] extra — the
    factory references it for every lane. A missing [gpu] extra surfaces as a
    clear, actionable ImportError instead of a deep transformers traceback."""
    try:
        from transformers import AutoModel
    except ImportError as exc:
        raise ImportError(
            "the manga lane needs the GPU extra: pip install 'comicpipe[gpu]'"
        ) from exc

    model = AutoModel.from_pretrained(_MODEL_NAME, trust_remote_code=True).cuda()
    return model.eval()  # type: ignore[no-any-return]


def _read_rgb(page: Path) -> np.ndarray:
    """Read a page as a grayscale-normalised RGB uint8 array (HxWx3), the input
    format Magi's model card expects (Image.convert('L').convert('RGB'))."""
    with Image.open(page) as im:
        return np.asarray(im.convert("L").convert("RGB"))


def _to_panel(box: list[float], width: int, height: int, order: int) -> DetectedPanel:
    """Map a Magi [x1,y1,x2,y2] absolute-pixel box to a bounds-clamped
    rectangular polygon at the given reading-order index."""
    x1, y1, x2, y2 = (int(round(v)) for v in box[:4])
    x1, x2 = sorted((max(0, min(x1, width)), max(0, min(x2, width))))
    y1, y2 = sorted((max(0, min(y1, height)), max(0, min(y2, height))))
    return DetectedPanel(points=[[x1, y1], [x2, y1], [x2, y2], [x1, y2]], order=order)


def sort_boxes_ltr(panels: list[DetectedPanel]) -> list[DetectedPanel]:
    """Re-number panels into Western row-major reading order: group into
    horizontal bands (panels whose vertical centers fall within a band), order
    bands top-to-bottom, and order panels left-to-right within each band. Returns
    new DetectedPanels with order reassigned; geometry unchanged."""
    def vcenter(p: DetectedPanel) -> float:
        ys = [pt[1] for pt in p.points]
        return (min(ys) + max(ys)) / 2

    def top(p: DetectedPanel) -> int:
        return min(pt[1] for pt in p.points)

    def height(p: DetectedPanel) -> int:
        ys = [pt[1] for pt in p.points]
        return max(ys) - min(ys)

    def left(p: DetectedPanel) -> int:
        return min(pt[0] for pt in p.points)

    remaining = sorted(panels, key=top)
    bands: list[list[DetectedPanel]] = []
    for panel in remaining:
        placed = False
        for band in bands:
            ref = band[0]
            if top(ref) <= vcenter(panel) <= top(ref) + height(ref):
                band.append(panel)
                placed = True
                break
        if not placed:
            bands.append([panel])
    ordered: list[DetectedPanel] = []
    rank = 0
    for band in bands:
        for panel in sorted(band, key=left):
            ordered.append(DetectedPanel(points=panel.points, order=rank))
            rank += 1
    return ordered


def _result_to_segmentation(
    image_name: str, img: np.ndarray, res: dict[str, Any]
) -> PageSegmentation:
    height, width = int(img.shape[0]), int(img.shape[1])
    panels = [_to_panel(box, width, height, i) for i, box in enumerate(res["panels"])]
    confidence = 1.0 if panels else 0.0
    return PageSegmentation(image_name, width, height, panels, confidence)


class MagiSegmenter:
    """Manga lane. Magi v1 detects panels and returns them already in manga
    (right-to-left, top-to-bottom) reading order, so panel order is the list
    index and page confidence is 1.0 whenever panels are found — Magi returns
    boxes already in manga reading order, so no reading-order post-processing
    is needed. Pass `model`
    to inject a fake in tests; otherwise the real model loads lazily on the GPU."""

    def __init__(self, model: _MagiModel | None = None, batch_size: int = 4) -> None:
        self._model = model
        self._owns_model = False  # True once we lazily load the real Magi
        self._batch_size = batch_size

    def segment(self, pages: list[Path]) -> list[PageSegmentation]:
        if not pages:
            return []
        model = self._model
        if model is None:
            model = _load_model()
            self._model = model
            self._owns_model = True
        out: list[PageSegmentation] = []
        # Infer in bounded chunks: a full volume in one call exhausts GPU memory
        # (a 192-page batch tried to allocate >15 GiB). Reading and inferring per
        # chunk also bounds host memory. Pages and results stay 1:1 in order.
        for start in range(0, len(pages), self._batch_size):
            chunk = pages[start : start + self._batch_size]
            images = [_read_rgb(p) for p in chunk]
            results = self._infer(model, images)
            for page, img, res in zip(chunk, images, results):
                out.append(_result_to_segmentation(page.name, img, res))
        return out

    def detect_page(self, page: Path) -> PageSegmentation:
        """Detect panels on a single page (Magi's native order). Used as a panel
        detector for the Western fallback, where the caller re-sorts into LTR."""
        model = self._model
        if model is None:
            model = _load_model()
            self._model = model
            self._owns_model = True
        img = _read_rgb(page)
        res = self._infer(model, [img])[0]
        return _result_to_segmentation(page.name, img, res)

    def _infer(
        self, model: _MagiModel, images: list[np.ndarray]
    ) -> list[dict[str, Any]]:
        """Run detection. torch.no_grad is applied only to a model we loaded
        ourselves; an injected (test) model has no autograd graph, so the
        unit-test path never imports torch."""
        if not self._owns_model:
            return model.predict_detections_and_associations(images)
        import torch

        with torch.no_grad():
            return model.predict_detections_and_associations(images)
