from __future__ import annotations

import shutil
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

from comicpipe.manifest import Manifest

ACBF_NS = "http://www.acbf.info/xml/text/1.1"


def _q(tag: str) -> str:
    return f"{{{ACBF_NS}}}{tag}"


def _safe_book_id(book_id: str) -> str:
    """Reject a book_id that is not a single safe filename component.

    book_id flows from source metadata, so using it raw in a path would permit
    traversal (e.g. '../x'). Require it to equal its own basename.
    """
    if book_id in ("", ".", "..") or Path(book_id).name != book_id:
        raise ValueError(f"unsafe book_id for filename: {book_id!r}")
    return book_id


_ACBF_ACTIVITIES = [
    ("writer", "Writer"), ("penciller", "Penciller"),
    ("inker", "Inker"), ("colorist", "Colorist"),
]


def _add_authors(book_info: ET.Element, metadata: dict[str, str]) -> None:
    for key, activity in _ACBF_ACTIVITIES:
        value = metadata.get(key)
        if not value:
            continue
        for name in (n.strip() for n in value.split(",") if n.strip()):
            author = ET.SubElement(book_info, _q("author"))
            author.set("activity", activity)
            ET.SubElement(author, _q("nickname")).text = name


def build_acbf_xml(manifest: Manifest) -> ET.ElementTree:
    """Build an ACBF XML tree.

    Frames are written per page in ascending Panel.order; ACBF encodes reading
    order implicitly as document order, so emission sequence IS reading order.
    """
    ET.register_namespace("", ACBF_NS)
    root = ET.Element(_q("ACBF"))
    book_info = ET.SubElement(ET.SubElement(root, _q("meta-data")), _q("book-info"))
    metadata = manifest.metadata
    _add_authors(book_info, metadata)
    ET.SubElement(book_info, _q("book-title")).text = metadata.get("title") or manifest.book_id
    if metadata.get("genre"):
        ET.SubElement(book_info, _q("genre")).text = metadata["genre"]
    if metadata.get("summary"):
        annotation = ET.SubElement(book_info, _q("annotation"))
        ET.SubElement(annotation, _q("p")).text = metadata["summary"]
    if metadata.get("language"):
        languages = ET.SubElement(book_info, _q("languages"))
        text_layer = ET.SubElement(languages, _q("text-layer"))
        text_layer.set("lang", metadata["language"])
        text_layer.set("show", "false")
    if metadata.get("series"):
        sequence = ET.SubElement(book_info, _q("sequence"))
        sequence.set("title", metadata["series"])
        sequence.text = metadata.get("number", "")

    body = ET.SubElement(root, _q("body"))
    for page in manifest.pages:
        page_el = ET.SubElement(body, _q("page"))
        ET.SubElement(page_el, _q("image")).set("href", page.image)
        for panel in sorted(page.panels, key=lambda p: p.order):
            frame_el = ET.SubElement(page_el, _q("frame"))
            frame_el.set("points", " ".join(f"{x},{y}" for x, y in panel.points))
    return ET.ElementTree(root)


def emit_acbf(
    manifest: Manifest,
    pages_dir: Path,
    out_dir: Path,
    bundle: bool = True,
) -> Path:
    """Write `<book_id>.acbf` plus referenced page images into out_dir.

    Default (bundle=True) zips the .acbf and its images into
    `<book_id>.acbf.zip` and returns that path. With bundle=False, writes the
    files loose and returns the .acbf path.

    Raises ValueError if book_id is unsafe as a filename, or if two pages share
    a page-image filename (which would silently clobber on disk / in the zip).
    """
    book_id = _safe_book_id(manifest.book_id)
    images = [page.image for page in manifest.pages]
    if len(images) != len(set(images)):
        raise ValueError("manifest has duplicate page image filenames")

    out_dir.mkdir(parents=True, exist_ok=True)
    acbf_path = out_dir / f"{book_id}.acbf"
    build_acbf_xml(manifest).write(acbf_path, encoding="UTF-8", xml_declaration=True)
    for page in manifest.pages:
        shutil.copy(pages_dir / page.image, out_dir / page.image)

    if not bundle:
        return acbf_path

    zip_path = out_dir / f"{book_id}.acbf.zip"
    with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(acbf_path, acbf_path.name)
        for page in manifest.pages:
            zf.write(out_dir / page.image, page.image)
    return zip_path
