# src/01_tropomi_screen.py
"""Stage 1: TROPOMI regional screen around the Hassi Messaoud source.

Panels: (a) event-period anomaly, bias-corrected band; (b) same, uncorrected band;
(c) event minus season-matched after period, bias-corrected band.
Anomaly = pixel mean minus regional median (ppb).
"""
import csv

import ee
import matplotlib.pyplot as plt
import numpy as np
import rasterio
from matplotlib.colors import LinearSegmentedColormap
from matplotlib.patches import Rectangle
from rasterio.transform import from_origin
from scipy.ndimage import uniform_filter

from utils import DATA, OUTPUTS, init_ee, load_config, s2_aoi_lonlat_ring, snap

DIVERGING = ["#0e3d7e", "#257de0", "#efefef", "#ec4647", "#8c1c1d"]
TEXT = "#191919"


def grid(cfg):
    t, site = cfg["tropomi"], cfg["site"]
    res, half = t["grid_deg"], t["aoi_deg"] / 2
    west, north = snap(site["lon"] - half, res), snap(site["lat"] + half, res)
    n = int(round(t["aoi_deg"] / res))
    return west, north, res, n


def window_mean(col, band, window):
    start, end = window
    return col.filterDate(start, ee.Date(end).advance(1, "day")).select(band)


def fetch_means(cfg):
    t = cfg["tropomi"]
    west, north, res, n = grid(cfg)
    box = ee.Geometry.Rectangle([west, north - n * res, west + n * res, north])
    col = ee.ImageCollection(t["collection"]).filterBounds(box)
    ev, af = t["event_window"], t["after_window"]
    bc, raw = t["band_primary"], t["band_check"]
    img = ee.Image.cat([
        window_mean(col, bc, ev).mean().rename("event_bc"),
        window_mean(col, raw, ev).mean().rename("event_raw"),
        window_mean(col, bc, af).mean().rename("after_bc"),
        window_mean(col, bc, ev).count().rename("n_event"),
        window_mean(col, bc, af).count().rename("n_after"),
    ]).toFloat().unmask(-9999)
    arr = ee.data.computePixels({
        "expression": img,
        "fileFormat": "NUMPY_NDARRAY",
        "grid": {
            "dimensions": {"width": n, "height": n},
            "affineTransform": {"scaleX": res, "shearX": 0, "translateX": west,
                                "shearY": 0, "scaleY": -res, "translateY": north},
            "crsCode": "EPSG:4326",
        },
    })
    out = {}
    for name in arr.dtype.names:
        a = arr[name].astype("float64")
        a[a == -9999] = np.nan
        out[name] = a
    return out


def save_geotiff(layers, cfg, path):
    west, north, res, n = grid(cfg)
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="GTiff", width=n, height=n, count=len(layers),
                       dtype="float32", crs="EPSG:4326", nodata=np.nan,
                       transform=from_origin(west, north, res, res), compress="deflate") as dst:
        for i, (name, a) in enumerate(layers.items(), start=1):
            dst.write(a.astype("float32"), i)
            dst.set_band_description(i, name)


def nan_box_mean(a, k, min_valid=0.5):
    valid = np.isfinite(a).astype(float)
    s = uniform_filter(np.where(valid > 0, a, 0.0), size=k, mode="constant")
    v = uniform_filter(valid, size=k, mode="constant")
    with np.errstate(invalid="ignore", divide="ignore"):
        m = s / v
    m[v < min_valid] = np.nan
    return m


def source_window(cfg):
    west, north, res, _ = grid(cfg)
    k = int(round(cfg["tropomi"]["source_box_deg"] / res))
    col = (cfg["site"]["lon"] - west) / res
    row = (north - cfg["site"]["lat"]) / res
    c0, r0 = int(round(col - k / 2)), int(round(row - k / 2))
    return slice(r0, r0 + k), slice(c0, c0 + k), k


def summarise(name, values, anomaly, n_days, cfg):
    rows, cols, k = source_window(cfg)
    src = np.nanmean(anomaly[rows, cols])
    smooth = nan_box_mean(anomaly, k)
    pool = smooth[np.isfinite(smooth)]
    med = np.median(pool)
    mad = np.median(np.abs(pool - med))
    return {
        "panel": name,
        "regional_median_ppb": round(float(np.nanmedian(values)), 2),
        "source_area_anomaly_ppb": round(float(src), 2),
        "percentile_rank": round(float(100 * np.mean(pool < src)), 1),
        "robust_z": round(float((src - med) / (1.4826 * mad)), 2),
        "source_area_mean_valid_days": round(float(np.nanmean(n_days[rows, cols])), 1),
    }


def plot(panels, cfg, path):
    west, north, res, n = grid(cfg)
    extent = [west, west + n * res, north - n * res, north]
    vmax = max(np.nanpercentile(np.abs(a), 98) for _, a in panels)
    vmax = float(np.ceil(vmax))
    cmap = LinearSegmentedColormap.from_list("div", DIVERGING)
    cmap.set_bad("#ffffff")
    site = cfg["site"]
    rows, cols, k = source_window(cfg)
    sb_w, sb_n = west + cols.start * res, north - rows.start * res
    ring = np.array(s2_aoi_lonlat_ring(cfg))

    fig, axes = plt.subplots(1, 3, figsize=(15, 5.6), constrained_layout=True)
    for ax, (title, a) in zip(axes, panels):
        im = ax.imshow(a, extent=extent, cmap=cmap, vmin=-vmax, vmax=vmax,
                       interpolation="nearest")
        ax.add_patch(Rectangle((sb_w, sb_n - k * res), k * res, k * res, fill=False,
                               ec=TEXT, lw=1, ls="--"))
        ax.plot(ring[:, 0], ring[:, 1], color=TEXT, lw=1)
        ax.plot(site["lon"], site["lat"], marker="o", ms=8, mfc="none", mec="#ffffff", mew=3)
        ax.plot(site["lon"], site["lat"], marker="o", ms=8, mfc="none", mec=TEXT, mew=1.5)
        ax.set_title(title, color=TEXT, fontsize=11, loc="left")
        ax.set_xlabel("Longitude (deg E)", color="#666666")
        ax.tick_params(colors="#666666", labelsize=8)
    axes[0].set_ylabel("Latitude (deg N)", color="#666666")
    cb = fig.colorbar(im, ax=axes, shrink=0.85, pad=0.01)
    cb.set_label("XCH4 anomaly vs regional median (ppb)", color=TEXT)
    cb.ax.tick_params(colors="#666666")
    fig.suptitle("TROPOMI regional screen, Hassi Messaoud (3 x 3 deg). Circle: source; "
                 "dashed: 10 km source area; solid: 4 km Sentinel-2 AOI; white: no data",
                 color=TEXT, fontsize=10)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    cfg = load_config()
    init_ee(cfg)
    m = fetch_means(cfg)
    save_geotiff(m, cfg, DATA / "tropomi" / "tropomi_means.tif")

    diff = m["event_bc"] - m["after_bc"]
    n_both = np.fmin(m["n_event"], m["n_after"])
    layers = [
        ("(a) Event period, bias-corrected", m["event_bc"], m["n_event"]),
        ("(b) Event period, uncorrected", m["event_raw"], m["n_event"]),
        ("(c) Event minus after period, bias-corrected", diff, n_both),
    ]
    panels, rows = [], []
    for title, values, n_days in layers:
        anomaly = values - np.nanmedian(values)
        panels.append((title, anomaly))
        rows.append(summarise(title, values, anomaly, n_days, cfg))

    plot(panels, cfg, OUTPUTS / "figures" / "01_tropomi_screen.png")
    table = OUTPUTS / "tables" / "01_tropomi_summary.csv"
    table.parent.mkdir(parents=True, exist_ok=True)
    with open(table, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=rows[0].keys())
        w.writeheader()
        w.writerows(rows)
    for r in rows:
        print(r)


if __name__ == "__main__":
    main()
