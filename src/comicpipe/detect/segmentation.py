from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Protocol


@dataclass
class DetectedPanel:
    points: list[list[int]]
    order: int


@dataclass
class PageSegmentation:
    image: str
    width: int
    height: int
    panels: list[DetectedPanel] = field(default_factory=list)
    confidence: float = 1.0
    failure: str | None = None


def centroid(points: list[list[int]]) -> tuple[float, float]:
    xs = [p[0] for p in points]
    ys = [p[1] for p in points]
    return (sum(xs) / len(xs), sum(ys) / len(ys))


class Segmenter(Protocol):
    def segment(self, pages: list[Path]) -> list[PageSegmentation]: ...
