from comicpipe.detect.segmentation import DetectedPanel, PageSegmentation, centroid


def test_centroid_of_rectangle():
    assert centroid([[0, 0], [100, 0], [100, 200], [0, 200]]) == (50.0, 100.0)


def test_page_segmentation_holds_panels():
    seg = PageSegmentation(
        image="page_0001.png",
        width=100,
        height=300,
        panels=[DetectedPanel(points=[[0, 0], [10, 0], [10, 10], [0, 10]], order=0)],
        confidence=0.9,
    )
    assert seg.panels[0].order == 0
    assert seg.confidence == 0.9
