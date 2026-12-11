# src/utils.py
from pathlib import Path

import ee
import yaml
from pyproj import Transformer

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / "data"
OUTPUTS = ROOT / "outputs"


def load_config(path=ROOT / "config.yaml"):
    with open(path) as f:
        return yaml.safe_load(f)


def init_ee(cfg):
    ee.Initialize(project=cfg["gee"]["project"])


def snap(value, step):
    return round(value / step) * step


def s2_aoi_bounds(cfg):
    """4 x 4 km AOI in the S2 tile CRS, edges snapped to the 20 m pixel grid.

    Returns (xmin, ymin, xmax, ymax) in metres.
    """
    aoi, site = cfg["aoi"], cfg["site"]
    to_utm = Transformer.from_crs("EPSG:4326", aoi["crs"], always_xy=True)
    x0, y0 = to_utm.transform(site["lon"], site["lat"])
    half, px = aoi["size_m"] / 2, aoi["pixel_size_m"]
    xmin, ymin = snap(x0 - half, px), snap(y0 - half, px)
    return xmin, ymin, xmin + aoi["size_m"], ymin + aoi["size_m"]


def s2_aoi_ee(cfg):
    """S2 AOI as an ee.Geometry in the tile CRS (planar, not geodesic)."""
    return ee.Geometry.Rectangle(list(s2_aoi_bounds(cfg)), ee.Projection(cfg["aoi"]["crs"]), False)


def s2_collection(cfg, start, end):
    """S2 L1C images on the configured tile over the AOI, end date inclusive."""
    return (ee.ImageCollection(cfg["s2"]["collection"])
            .filterBounds(s2_aoi_ee(cfg))
            .filter(ee.Filter.eq("MGRS_TILE", cfg["site"]["s2_tile"]))
            .filterDate(start, ee.Date(end).advance(1, "day")))


def fetch_s2_bands(cfg, system_index, bands=("B11", "B12")):
    """TOA reflectance arrays (0-1) for one S2 image on the snapped 20 m AOI grid."""
    import numpy as np
    xmin, ymin, xmax, ymax = s2_aoi_bounds(cfg)
    px = cfg["aoi"]["pixel_size_m"]
    img = ee.Image(f"{cfg['s2']['collection']}/{system_index}").select(list(bands))
    arr = ee.data.computePixels({
        "expression": img.toFloat(),
        "fileFormat": "NUMPY_NDARRAY",
        "grid": {
            "dimensions": {"width": int((xmax - xmin) / px), "height": int((ymax - ymin) / px)},
            "affineTransform": {"scaleX": px, "shearX": 0, "translateX": xmin,
                                "shearY": 0, "scaleY": -px, "translateY": ymax},
            "crsCode": cfg["aoi"]["crs"],
        },
    })
    return {b: arr[b].astype("float64") / 10000.0 for b in bands}


def s2_aoi_lonlat_ring(cfg):
    """Corners of the S2 AOI as (lon, lat) pairs, closed ring, for plotting."""
    xmin, ymin, xmax, ymax = s2_aoi_bounds(cfg)
    to_ll = Transformer.from_crs(cfg["aoi"]["crs"], "EPSG:4326", always_xy=True)
    corners = [(xmin, ymin), (xmax, ymin), (xmax, ymax), (xmin, ymax), (xmin, ymin)]
    return [to_ll.transform(x, y) for x, y in corners]
