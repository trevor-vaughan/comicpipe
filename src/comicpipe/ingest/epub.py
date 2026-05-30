from __future__ import annotations

import posixpath
import re
import zipfile
from pathlib import Path
from urllib.parse import unquote
from xml.etree import ElementTree as ET

from comicpipe.ingest.result import IMAGE_EXTS, IngestResult, hash_file

_CONTAINER = "META-INF/container.xml"
# An xhtml page wraps its image in <img src> or an SVG <image xlink:href>.
_IMG_SRC = re.compile(rb'<img\b[^>]*?\bsrc="([^"]+)"', re.IGNORECASE)
_SVG_HREF = re.compile(rb'<image\b[^>]*?\b(?:xlink:href|href)="([^"]+)"', re.IGNORECASE)


def ingest_epub(source: Path, work_dir: Path) -> IngestResult:
    """Extract a fixed-layout comic EPUB's page images in OPF spine (reading)
    order. Each spine item is either an image directly or an (x)html page wrapping
    a single image; non-spine images (covers, decorations) are skipped. Output
    images are written to work_dir as normalized sequential page_NNNN names."""
    work_dir.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as zf:
        opf_name = _opf_path(zf)
        hrefs = _spine_image_order(zf, opf_name)
        pages: list[Path] = []
        for i, href in enumerate(hrefs, start=1):
            dest = work_dir / f"page_{i:04d}{Path(href).suffix.lower()}"
            dest.write_bytes(zf.read(href))
            pages.append(dest)
    return IngestResult(pages=pages, meta={}, source_hash=hash_file(source))


def _opf_path(zf: zipfile.ZipFile) -> str:
    """Resolve the OPF package path from META-INF/container.xml."""
    try:
        container = zf.read(_CONTAINER)
    except KeyError as exc:
        raise ValueError(f"not a valid EPUB (missing {_CONTAINER})") from exc
    try:
        root = ET.fromstring(container)
    except ET.ParseError as exc:
        raise ValueError("EPUB container.xml is malformed") from exc
    rootfile = root.find(".//{*}rootfile")
    full_path = rootfile.get("full-path") if rootfile is not None else None
    if not full_path:
        raise ValueError("EPUB container.xml has no rootfile full-path")
    return full_path


def _spine_image_order(zf: zipfile.ZipFile, opf_name: str) -> list[str]:
    """Return archive paths of page images in spine order. Each spine itemref is
    resolved through the manifest to either an image (used directly) or an (x)html
    document whose embedded image is extracted. Hrefs resolve relative to the
    referring file's directory; the manifest's media-types are not trusted for
    image detection (real EPUBs mislabel them), the file suffix is."""
    try:
        opf = ET.fromstring(zf.read(opf_name))
    except (KeyError, ET.ParseError) as exc:
        raise ValueError(f"EPUB OPF unreadable: {opf_name}") from exc
    opf_dir = posixpath.dirname(opf_name)

    manifest: dict[str, str] = {}
    for item in opf.findall(".//{*}manifest/{*}item"):
        item_id = item.get("id")
        href = item.get("href")
        if item_id and href:
            manifest[item_id] = href

    order: list[str] = []
    for itemref in opf.findall(".//{*}spine/{*}itemref"):
        idref = itemref.get("idref")
        href = manifest.get(idref) if idref else None
        if not href:
            continue
        doc_path = _join(opf_dir, href)
        if Path(doc_path).suffix.lower() in IMAGE_EXTS:
            order.append(doc_path)
            continue
        img = _image_in_document(zf, doc_path)
        if img is not None:
            order.append(img)
    return order


def _image_in_document(zf: zipfile.ZipFile, doc_path: str) -> str | None:
    """Find the page image referenced by an (x)html document, as an archive path
    resolved relative to the document's directory. Returns None if the document
    is unreadable or references no image."""
    try:
        body = zf.read(doc_path)
    except KeyError:
        return None
    match = _IMG_SRC.search(body) or _SVG_HREF.search(body)
    if match is None:
        return None
    src = match.group(1).decode("utf-8", "replace")
    return _join(posixpath.dirname(doc_path), src)


def _join(base: str, href: str) -> str:
    """Resolve href against base dir into a normalized archive path. EPUB hrefs
    are URL-encoded (a space is %20), so unquote to match the real zip entry
    name; also strip any URL fragment and collapse .. segments (zip entries use
    posix separators)."""
    href = unquote(href.split("#", 1)[0])
    return posixpath.normpath(posixpath.join(base, href))
