from __future__ import annotations

import json
import zipfile
from dataclasses import dataclass
from pathlib import Path
from xml.etree import ElementTree as ET

ACBF_NS = "http://www.acbf.info/xml/text/1.1"
MIN_FRAME_HEIGHT = 24  # px; below this a frame is a sliver (warning, not error)
_IMAGE_SUFFIXES = (".png", ".jpg", ".jpeg")


@dataclass
class Finding:
    book_id: str
    severity: str  # "error" | "warning"
    code: str
    message: str


def _q(tag: str) -> str:
    return f"{{{ACBF_NS}}}{tag}"


def _parse_points(text: str) -> list[tuple[int, int]] | None:
    points: list[tuple[int, int]] = []
    for token in text.split():
        if "," not in token:
            return None
        a, b = token.split(",", 1)
        try:
            points.append((int(a), int(b)))
        except ValueError:
            return None
    return points


def validate_book(book_dir: Path) -> list[Finding]:
    """Structurally validate one emitted book directory. Never raises; every
    problem (including unreadable artifacts) becomes a Finding. 'error' findings
    are real defects; 'warning' findings (thin sliver frames) are advisory."""
    bid = book_dir.name
    findings: list[Finding] = []

    def err(code: str, msg: str) -> None:
        findings.append(Finding(bid, "error", code, msg))

    def warn(code: str, msg: str) -> None:
        findings.append(Finding(bid, "warning", code, msg))

    manifest_path = book_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        err("manifest-unreadable", f"{manifest_path.name}: {exc}")
        return findings

    pages = manifest.get("pages", [])
    total_panels = sum(len(p.get("panels", [])) for p in pages)
    for page in pages:
        if not page.get("panels"):
            err("empty-page", f"{page.get('image')}: zero panels")

    acbf_path = book_dir / f"{bid}.acbf"
    root: ET.Element | None = None
    if not acbf_path.exists():
        err("acbf-missing", f"{acbf_path.name} not found")
    else:
        try:
            root = ET.fromstring(acbf_path.read_bytes())
        except (OSError, ET.ParseError) as exc:
            err("acbf-malformed", f"{acbf_path.name}: {exc}")
    if root is not None:
        if root.tag != _q("ACBF"):
            err("acbf-malformed", f"root element is {root.tag}, not ACBF")
        if root.find(f".//{_q('book-info')}/{_q('book-title')}") is None:
            err("acbf-missing-title", "no book-info/book-title")
        for page_el in root.iter(_q("page")):
            image_el = page_el.find(_q("image"))
            href = image_el.get("href") if image_el is not None else None
            if not href:
                err("page-no-image", "a page lacks an image href")
            frames = page_el.findall(_q("frame"))
            if not frames:
                err("page-no-frame", f"{href or '?'}: no frames")
            for frame in frames:
                points = _parse_points(frame.get("points", ""))
                if points is None or len(points) < 3:
                    err("frame-degenerate", f"bad points: {frame.get('points')!r}")
                    continue
                xs = [x for x, _ in points]
                ys = [y for _, y in points]
                w, h = max(xs) - min(xs), max(ys) - min(ys)
                if w <= 0 or h <= 0:
                    err("frame-degenerate", f"non-positive area: {frame.get('points')!r}")
                elif h < MIN_FRAME_HEIGHT:
                    warn("frame-sliver", f"frame only {h}px tall (< {MIN_FRAME_HEIGHT})")

    cbz_path = book_dir / f"{bid}.panels.cbz"
    if not cbz_path.exists():
        err("cbz-missing", f"{cbz_path.name} not found")
    else:
        try:
            with zipfile.ZipFile(cbz_path) as zf:
                count = sum(1 for n in zf.namelist() if n.lower().endswith(_IMAGE_SUFFIXES))
            if count != total_panels:
                err("panel-count-mismatch",
                    f"panels.cbz has {count} images, manifest has {total_panels} panels")
        except zipfile.BadZipFile as exc:
            err("cbz-unreadable", f"{cbz_path.name}: {exc}")

    bundle_path = book_dir / f"{bid}.acbf.zip"
    bundle_names: set[str] = set()
    if not bundle_path.exists():
        err("acbf-zip-missing", f"{bundle_path.name} not found")
    else:
        try:
            with zipfile.ZipFile(bundle_path) as zf:
                bundle_names = set(zf.namelist())
        except zipfile.BadZipFile as exc:
            err("acbf-zip-unreadable", f"{bundle_path.name}: {exc}")
    for page in pages:
        image = page.get("image")
        if not image:
            continue
        if not (book_dir / image).exists():
            err("image-missing", f"{image} absent from {bid}/")
        if bundle_path.exists() and bundle_names and image not in bundle_names:
            err("image-missing", f"{image} absent from {bundle_path.name}")

    return findings


def validate_run(out_dir: Path) -> list[Finding]:
    """Validate every book directory (one containing a manifest.json) under
    out_dir, in sorted order."""
    findings: list[Finding] = []
    for entry in sorted(out_dir.iterdir()):
        if entry.is_dir() and (entry / "manifest.json").exists():
            findings.extend(validate_book(entry))
    return findings
