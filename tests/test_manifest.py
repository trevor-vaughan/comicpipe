from comicpipe.manifest import Manifest, Page, Panel


def test_panel_bbox_from_polygon():
    panel = Panel(
        points=[[10, 20], [110, 20], [110, 220], [10, 220]],
        order=0,
        confidence=1.0,
        provenance="manual",
    )
    assert panel.bbox == (10, 20, 100, 200)


def test_manifest_round_trip(tmp_path):
    manifest = Manifest(
        book_id="book1",
        lane="western",
        source_hash="abc123",
        pages=[
            Page(
                image="p001.png",
                width=800,
                height=1200,
                panels=[
                    Panel(
                        points=[[0, 0], [100, 0], [100, 100], [0, 100]],
                        order=0,
                        confidence=0.9,
                        provenance="kumiko",
                    )
                ],
            )
        ],
    )
    out = tmp_path / "manifest.json"
    manifest.save(out)
    assert Manifest.load(out) == manifest


def test_manifest_round_trips_metadata(tmp_path):
    m = Manifest(
        book_id="bk", lane="western", source_hash="h",
        pages=[Page(image="p1.png", width=10, height=20,
                    panels=[Panel(points=[[0, 0], [10, 0], [10, 20], [0, 20]],
                                  order=0, confidence=1.0, provenance="western")])],
        metadata={"title": "T", "writer": "W"},
    )
    path = tmp_path / "manifest.json"
    m.save(path)
    loaded = Manifest.load(path)
    assert loaded.metadata == {"title": "T", "writer": "W"}


def test_manifest_metadata_defaults_empty(tmp_path):
    m = Manifest(book_id="bk", lane="western", source_hash="h", pages=[])
    path = tmp_path / "manifest.json"
    m.save(path)
    assert Manifest.load(path).metadata == {}


def test_manifest_round_trips_detector_failures(tmp_path):
    m = Manifest(book_id="bk", lane="western", source_hash="h", pages=[],
                 detector_failures={"page_0158.jpg": "kumiko-timeout"})
    path = tmp_path / "manifest.json"
    m.save(path)
    assert Manifest.load(path).detector_failures == {"page_0158.jpg": "kumiko-timeout"}
