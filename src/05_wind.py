# src/05_wind.py
"""Stage 5.1: 10 m wind at the source at each S2 pass, GEOS-FP (primary) and ERA5.

GEOS-FP: hourly means (tavg1_2d_slv_Nx) from NASA's OPeNDAP server, the hour containing the
pass, bilinear between the 4 surrounding grid points. ERA5: hourly instantaneous fields in GEE,
bilinear in space, linear in time between the hours either side of the pass.
"""
import re
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor

import ee
import numpy as np
import pandas as pd

from utils import DATA, OUTPUTS, init_ee, load_config


def speed_dir(u, v):
    """Speed (m/s) and direction the wind blows towards (deg from north)."""
    return float(np.hypot(u, v)), float(np.degrees(np.arctan2(u, v)) % 360)


def geosfp_wind(cfg, when):
    w, site = cfg["wind"], cfg["site"]
    g = w["geosfp_grid"]
    t0 = pd.Timestamp(w["geosfp_t0"]) - pd.Timedelta(minutes=30)
    k = int((when - t0) // pd.Timedelta(hours=1))
    fi, fj = (site["lat"] - g["lat0"]) / g["dlat"], (site["lon"] - g["lon0"]) / g["dlon"]
    i, j = int(np.floor(fi)), int(np.floor(fj))
    sub = f"[{k}:{k}][{i}:{i + 1}][{j}:{j + 1}]"
    cache = DATA / "wind" / f"geosfp_{k}_{i}_{j}.txt"
    if cache.exists():
        text = cache.read_text()
    else:
        for attempt in range(4):
            try:
                with urllib.request.urlopen(f"{w['geosfp_opendap']}.ascii?u10m{sub},v10m{sub}",
                                            timeout=300) as r:
                    text = r.read().decode()
                break
            except (TimeoutError, OSError):
                if attempt == 3:
                    raise
                time.sleep(10)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(text)
    out = {}
    for name in ("u10m", "v10m"):
        block = text.split(f"{name}, [1][2][2]")[1]
        rows = re.findall(r"\[0\]\[(\d)\], (\S+), (\S+)", block)[:2]
        a = np.array([[float(x), float(y)] for _, x, y in rows])
        ty, tx = fi - i, fj - j
        out[name] = (a[0, 0] * (1 - tx) + a[0, 1] * tx) * (1 - ty) + (a[1, 0] * (1 - tx) + a[1, 1] * tx) * ty
    return out["u10m"], out["v10m"]


def era5_wind(cfg, times):
    pt = ee.Geometry.Point(cfg["site"]["lon"], cfg["site"]["lat"])
    col = ee.ImageCollection(cfg["wind"]["era5_collection"]).select(
        ["u_component_of_wind_10m", "v_component_of_wind_10m"])

    def at(hour):
        img = col.filterDate(hour, ee.Date(hour).advance(1, "hour")).first().resample("bilinear")
        return img.reduceRegion(ee.Reducer.first(), pt, 1000)

    hours = sorted({h for t in times for h in (t.floor("h"), t.floor("h") + pd.Timedelta(hours=1))})
    vals = dict(zip(hours, ee.List([at(h.strftime("%Y-%m-%dT%H:%M:%S")) for h in hours]).getInfo()))
    out = []
    for t in times:
        h0, f = t.floor("h"), (t - t.floor("h")) / pd.Timedelta(hours=1)
        a, b = vals[h0], vals[h0 + pd.Timedelta(hours=1)]
        out.append(tuple((1 - f) * a[k] + f * b[k] for k in ("u_component_of_wind_10m",
                                                              "v_component_of_wind_10m")))
    return out


def main():
    cfg = load_config()
    init_ee(cfg)
    masks = pd.read_csv(OUTPUTS / "tables" / "04_plume_masks.csv")
    st = pd.read_csv(OUTPUTS / "tables" / "02_scene_table.csv")[["date", "datetime_utc"]]
    df = masks[["date", "period", "tier", "quality"]].merge(st.drop_duplicates("date"), on="date")
    times = [pd.Timestamp(t).tz_localize(None) for t in df["datetime_utc"]]

    with ThreadPoolExecutor(2) as ex:
        geos = list(ex.map(lambda t: geosfp_wind(cfg, t), times))
    era = era5_wind(cfg, times)

    for name, uv in (("geosfp", geos), ("era5", era)):
        df[f"u_{name}"] = [round(u, 3) for u, _ in uv]
        df[f"v_{name}"] = [round(v, 3) for _, v in uv]
        sd = [speed_dir(u, v) for u, v in uv]
        df[f"ws_{name}"] = [round(s, 3) for s, _ in sd]
        df[f"dir_to_{name}"] = [round(d) for _, d in sd]
    df.to_csv(OUTPUTS / "tables" / "05_wind.csv", index=False)

    ev = df[df["period"] == "event"]
    print(ev[["ws_geosfp", "ws_era5"]].describe(percentiles=[.1, .25, .5, .75]).round(2).to_string())
    ratio = ev["ws_era5"] / ev["ws_geosfp"]
    print(f"ERA5/GEOS-FP speed ratio: median {ratio.median():.2f}, 10-90% "
          f"{ratio.quantile(.1):.2f}-{ratio.quantile(.9):.2f}; r = "
          f"{np.corrcoef(ev['ws_geosfp'], ev['ws_era5'])[0, 1]:.2f}")
    ddir = np.abs((ev["dir_to_geosfp"] - ev["dir_to_era5"] + 180) % 360 - 180)
    for lo, hi in ((0, 2), (2, 4), (4, 99)):
        sel = (ev["ws_geosfp"] >= lo) & (ev["ws_geosfp"] < hi)
        print(f"GEOS-FP {lo}-{hi} m/s: n {sel.sum()}, median direction difference {ddir[sel].median():.0f} deg")
    print(df[df["date"].isin(["2019-11-20", "2019-12-05", "2020-06-27"])][
        ["date", "ws_geosfp", "dir_to_geosfp", "ws_era5", "dir_to_era5"]].to_string(index=False))


if __name__ == "__main__":
    main()
