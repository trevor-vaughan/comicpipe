import io

import rarfile
from PIL import Image

from comicpipe.ingest.cbr import ingest_cbr
from comicpipe.synthetic import make_page


class _FakeArchive:
    """Minimal namelist()/read() stand-in for rarfile.RarFile."""

    def __init__(self, _source):
        self._data: dict[str, bytes] = {}
        for name, color in [("02.png", (0, 0, 255)), ("01.png", (255, 0, 0))]:
            buf = io.BytesIO()
            make_page([(0, 0, 10, 10)], [color], size=(20, 20)).save(buf, format="PNG")
            self._data[name] = buf.getvalue()
        self._data["skip.txt"] = b"ignore"

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def namelist(self):
        return list(self._data)

    def read(self, name):
        return self._data[name]


def test_ingest_cbr_uses_rarfile_backend(tmp_path, monkeypatch):
    (tmp_path / "book.cbr").write_bytes(b"stub")
    monkeypatch.setattr(rarfile, "RarFile", _FakeArchive)
    result = ingest_cbr(tmp_path / "book.cbr", tmp_path / "work")
    assert [p.name for p in result.pages] == ["page_0001.png", "page_0002.png"]
    assert Image.open(result.pages[0]).getpixel((5, 5)) == (255, 0, 0)  # 01.png first
    assert result.source_hash != ""
