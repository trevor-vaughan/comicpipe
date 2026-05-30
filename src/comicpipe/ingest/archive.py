from __future__ import annotations

from pathlib import Path
from typing import Callable, ContextManager, Protocol
from xml.etree import ElementTree as ET

from comicpipe.ingest.result import IMAGE_EXTS, IngestResult, hash_file, natural_key


class _Archive(Protocol):
    def namelist(self) -> list[str]: ...
    def read(self, name: str) -> bytes: ...


def _is_appledouble(name: str) -> bool:
    """True for macOS resource-fork sidecars an archive zipped on macOS carries
    alongside each file: entries under a `__MACOSX/` directory, or whose
    basename starts with `._`. These share the page's image suffix but are
    AppleDouble metadata, not images."""
    parts = Path(name).parts
    return "__MACOSX" in parts or Path(name).name.startswith("._")


def ingest_archive(
    open_archive: Callable[[Path], ContextManager[_Archive]],
    source: Path,
    work_dir: Path,
) -> IngestResult:
    """Extract image entries from a zip/rar-like archive into work_dir under
    normalized, natural-sorted sequential names, and parse ComicInfo.xml if
    present. `open_archive(source)` must yield an object exposing
    namelist()/read() (zipfile.ZipFile and rarfile.RarFile both do)."""
    work_dir.mkdir(parents=True, exist_ok=True)
    with open_archive(source) as arc:
        names = arc.namelist()
        image_names = sorted(
            (n for n in names
             if Path(n).suffix.lower() in IMAGE_EXTS and not _is_appledouble(n)),
            key=lambda n: natural_key(Path(n).name),
        )
        pages: list[Path] = []
        for i, name in enumerate(image_names, start=1):
            dest = work_dir / f"page_{i:04d}{Path(name).suffix.lower()}"
            dest.write_bytes(arc.read(name))
            pages.append(dest)
        meta = _read_comicinfo(arc, names)
    return IngestResult(pages=pages, meta=meta, source_hash=hash_file(source))


_COMICINFO_FIELDS = {
    "Title": "title", "Series": "series", "Number": "number",
    "Writer": "writer", "Penciller": "penciller", "Inker": "inker",
    "Colorist": "colorist", "Summary": "summary", "Genre": "genre",
    "LanguageISO": "language", "Manga": "manga",
}


def _read_comicinfo(arc: _Archive, names: list[str]) -> dict[str, str]:
    target = next((n for n in names if Path(n).name.lower() == "comicinfo.xml"), None)
    if target is None:
        return {}
    try:
        root = ET.fromstring(arc.read(target))
    except ET.ParseError:
        return {}
    meta: dict[str, str] = {}
    for tag, key in _COMICINFO_FIELDS.items():
        text = root.findtext(tag)
        if text and text.strip():
            meta[key] = text.strip()
    return meta
