from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any


@dataclass
class Panel:
    points: list[list[int]]  # polygon: [[x, y], ...] in reading-relevant geometry
    order: int               # 0-based reading order within the page
    confidence: float
    provenance: str          # lane or recovery source: "western" | "webtoon" | "manga" | "magi-western" | "full-page" | "manual"

    @property
    def bbox(self) -> tuple[int, int, int, int]:
        xs = [p[0] for p in self.points]
        ys = [p[1] for p in self.points]
        return (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))


@dataclass
class Page:
    image: str  # filename of the page image, relative to a pages directory
    width: int
    height: int
    panels: list[Panel] = field(default_factory=list)


@dataclass
class Manifest:
    book_id: str
    lane: str  # "western" | "manga" | "webtoon"
    source_hash: str
    pages: list[Page] = field(default_factory=list)
    metadata: dict[str, str] = field(default_factory=dict)
    detector_failures: dict[str, str] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Manifest":
        pages = [
            Page(
                image=p["image"],
                width=p["width"],
                height=p["height"],
                panels=[Panel(**panel) for panel in p["panels"]],
            )
            for p in data["pages"]
        ]
        return cls(
            book_id=data["book_id"],
            lane=data["lane"],
            source_hash=data["source_hash"],
            pages=pages,
            metadata=data.get("metadata", {}),
            detector_failures=data.get("detector_failures", {}),
        )

    def save(self, path: Path) -> None:
        path.write_text(json.dumps(self.to_dict(), indent=2), encoding="utf-8")

    @classmethod
    def load(cls, path: Path) -> "Manifest":
        return cls.from_dict(json.loads(path.read_text(encoding="utf-8")))
