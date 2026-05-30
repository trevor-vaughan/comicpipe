"""Generate a synthetic webtoon library for the E2E suite."""
import sys
from pathlib import Path

import numpy as np
from PIL import Image


def main(dest: str) -> None:
    lib = Path(dest)
    book = lib / "demo_webtoon"
    book.mkdir(parents=True, exist_ok=True)
    arr = np.full((1000, 200, 3), 255, dtype=np.uint8)
    ramp = np.arange(200, dtype=np.uint8)
    for top, bottom in [(0, 300), (350, 650), (700, 1000)]:
        arr[top:bottom, :, 0] = ramp
        arr[top:bottom, :, 1] = 0
    Image.fromarray(arr).save(book / "01.png")


if __name__ == "__main__":
    main(sys.argv[1])
