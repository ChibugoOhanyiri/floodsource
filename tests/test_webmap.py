"""FS-052 test: overlay PNG reprojection gives lat/lon corners near the source raster."""

import numpy as np
from PIL import Image
from rasterio.transform import from_origin

from floodsource import webmap


def test_overlay_png_corners_and_colours(tmp_path):
    arr = np.zeros((20, 20), "uint8")
    arr[:10] = 1  # northern half class 1
    prof = {"crs": "EPSG:32632", "transform": from_origin(400000, 520000, 30, 30)}
    (s, w), (n, e) = webmap.overlay_png(arr, prof, {1: (255, 0, 0, 255)}, tmp_path / "o.png")
    assert 8.09 < w < e < 8.11 and 4.69 < s < n < 4.71  # 600 m square near Mbo
    img = np.asarray(Image.open(tmp_path / "o.png"))
    assert img[1, img.shape[1] // 2, 0] == 255 and img[-2, img.shape[1] // 2, 3] == 0  # red top, clear bottom
