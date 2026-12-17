# src/04_plume_mask.py
"""Stage 4: plume masks, IME and detection tier per date.

Mask: scene 95th percentile + 3x3 median filter (Varon et al. 2021), then grown from the source
across gaps <= grow_gap_m. IME uses dOmega minus the scene background (median >1 km from source,
outside the mask). Scene quality: share of the smoothed scene (away from source and plume) far
from its median; "flagged" scenes are excluded from rate statistics.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import LinearSegmentedColormap
from rasterio.transform import from_origin
from scipy.ndimage import binary_dilation, gaussian_filter, label, median_filter

from mbmp import source_distance
from utils import OUTPUTS, inner_box, load_config, s2_aoi_bounds

M_CH4 = 0.01604  # kg/mol
DIVERGING = ["#0e3d7e", "#257de0", "#efefef", "#ec4647", "#8c1c1d"]
TEXT, MUTED, MASK = "#191919", "#666666", "#f47230"
FLAGGED = ["2019-10-16", "2019-10-29", "2019-11-08", "2020-09-03", "2020-09-25"]


def disk(radius_px):
    y, x = np.mgrid[-radius_px:radius_px + 1, -radius_px:radius_px + 1]
    return x * x + y * y <= radius_px * radius_px


def plume_mask(a, dist, inner, mk, px_m):
    """Threshold from the central box only; growth may continue into the wider area."""
    base = median_filter(a > np.percentile(a[inner], mk["threshold_percentile"]), mk["median_filter_px"])
    lab, _ = label(base)
    keep = np.isin(lab, np.unique(lab[(dist <= mk["seed_radius_m"]) & (lab > 0)])) & (lab > 0)
    reach = disk(int(round(mk["grow_gap_m"] / px_m)))
    while True:
        grown = np.isin(lab, np.unique(lab[binary_dilation(keep, reach) & (lab > 0)])) & (lab > 0)
        if grown.sum() == keep.sum():
            return keep
        keep = grown


def tier(ime, mk):
    if ime > mk["detected_ime_kg"]:
        return "detected"
    return "possible" if ime > mk["possible_ime_kg"] else "none"


def artefact_frac(a, m, dist, inner, mk, px_m):
    q = mk["quality"]
    keep = inner & (dist > mk["background_min_dist_m"]) & ~binary_dilation(
        m, disk(int(round(q["plume_buffer_m"] / px_m))))
    sm = gaussian_filter(a, q["smooth_sigma_px"])[keep]
    return float(np.mean(np.abs(sm - np.median(sm)) > q["deviation_mol_m2"]))


def quality(frac, q):
    return "flagged" if frac > q["flag_frac"] else "ok"


def touches_edge(m):
    return bool(m[0].any() or m[-1].any() or m[:, 0].any() or m[:, -1].any())


def save_mask(m, cfg, path):
    xmin, ymin, xmax, ymax = s2_aoi_bounds(cfg, cfg["aoi"]["mask_size_m"])
    px = cfg["aoi"]["pixel_size_m"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="COG", width=m.shape[1], height=m.shape[0], count=1,
                       dtype="uint8", crs=cfg["aoi"]["crs"],
                       transform=from_origin(xmin, ymax, px, px)) as dst:
        dst.write(m.astype("uint8"), 1)


def process(cfg, folder="wide", save=True):
    mk, px, size = cfg["masking"], cfg["aoi"]["pixel_size_m"], cfg["aoi"]["mask_size_m"]
    dist, inner = source_distance(cfg, size), inner_box(cfg, size)
    summary = pd.read_csv(OUTPUTS / "tables" / "03_retrieval_summary.csv")
    rows, arrays = [], {}
    for d, period in zip(summary["date"], summary["period"]):
        path = OUTPUTS / "rasters" / folder / f"mbmp_{d}.tif"
        if not path.exists():
            continue
        with rasterio.open(path) as src:
            a = src.read(1)
        m = plume_mask(a, dist, inner, mk, px)
        bg = float(np.median(a[inner & (dist > mk["background_min_dist_m"]) & ~m]))
        ime = float((a[m] - bg).sum() * px * px * M_CH4)
        frac = artefact_frac(a, m, dist, inner, mk, px)
        rows.append({
            "date": d, "period": period, "mask_px": int(m.sum()),
            "area_m2": float(m.sum() * px * px), "L_m": float(np.sqrt(m.sum()) * px),
            "background_mol_m2": round(bg, 4), "ime_kg": round(ime, 1), "tier": tier(ime, mk),
            "ime_inside_4km_kg": round(float((a[m & inner] - bg).sum() * px * px * M_CH4), 1),
            "max_dist_m": float(dist[m].max()) if m.any() else 0.0,
            "leaves_4km_box": bool((m & ~inner).any()), "touches_edge": touches_edge(m),
            "artefact_frac": round(frac, 3), "quality": quality(frac, mk["quality"]),
        })
        if save:
            save_mask(m, cfg, OUTPUTS / "rasters" / "masks" / f"mask_{d}.tif")
        arrays[d] = (a, m)
    df = pd.DataFrame(rows)
    flare = df["date"].between(cfg["dates"]["flare_start"], cfg["dates"]["flare_end"])
    df["grp"] = np.where(df["period"] == "event", "event", np.where(flare, "flare", "control"))
    return df, arrays


def gallery(df, arrays, cfg, path):
    det = df[(df["period"] == "event") & (df["tier"] == "detected")].sort_values("date")
    pick = list(det["date"].iloc[np.linspace(0, len(det) - 1, 10).round().astype(int)])
    wide = list(df.loc[df["leaves_4km_box"] & (df["tier"] == "detected"), "date"])
    dates = sorted(set(pick[:6] + FLAGGED[:3] + wide + ["2019-11-20"]))[:16]
    cmap = LinearSegmentedColormap.from_list("div", DIVERGING)
    dist = source_distance(cfg, cfg["aoi"]["mask_size_m"])
    box = cfg["aoi"]["size_m"] / 2000
    r0, c0 = np.unravel_index(np.argmin(dist), dist.shape)
    half = dist.shape[0] * cfg["aoi"]["pixel_size_m"] / 2000
    ext = [-half, half, -half, half]
    sx = (c0 + 0.5) * cfg["aoi"]["pixel_size_m"] / 1000 - half
    sy = half - (r0 + 0.5) * cfg["aoi"]["pixel_size_m"] / 1000
    fig, axes = plt.subplots(4, 4, figsize=(15, 15.5), constrained_layout=True)
    for ax, d in zip(axes.ravel(), dates):
        a, m = arrays[d]
        r = df[df["date"] == d].iloc[0]
        ax.imshow(a, extent=ext, cmap=cmap, vmin=-0.5, vmax=0.5, interpolation="nearest")
        if m.any():
            ax.contour(m.astype(float), levels=[0.5], colors=MASK, linewidths=1.6,
                       extent=[-half, half, half, -half])
        ax.plot([sx - box, sx + box, sx + box, sx - box, sx - box],
                [sy - box, sy - box, sy + box, sy + box, sy - box], color=TEXT, lw=0.8, ls="--")
        ax.plot(sx, sy, "o", ms=8, mfc="none", mec="#ffffff", mew=3)
        ax.plot(sx, sy, "o", ms=8, mfc="none", mec=TEXT, mew=1.5)
        flag = f"  [quality: {r['quality']}]" if r["quality"] != "ok" else ""
        ax.set_title(f"{d} ({r['period']}){flag}\n{r['tier']}, IME {r['ime_kg']:,.0f} kg"
                     f"{', leaves 4 km box' if r['leaves_4km_box'] else ''}",
                     loc="left", fontsize=9.5, color=TEXT)
        ax.tick_params(labelsize=7, colors=MUTED)
    for ax in axes.ravel()[len(dates):]:
        ax.axis("off")
    fig.suptitle("Plume masks (orange outline) on MBMP methane, +/-0.5 mol/m2. Axes: km from "
                 "source; circle: source; dashed: central 4 km box (threshold, c, background)",
                 color=TEXT, fontsize=11)
    fig.savefig(path, dpi=130)
    plt.close(fig)


def main():
    cfg = load_config()
    df, arrays = process(cfg)
    df.to_csv(OUTPUTS / "tables" / "04_plume_masks.csv", index=False)
    gallery(df, arrays, cfg, OUTPUTS / "figures" / "04_mask_gallery.png")

    print(pd.crosstab(df["grp"], df["tier"], margins=True))
    det = df[(df["grp"] == "event") & (df["tier"] == "detected")]
    print(f"Detected events: median IME {det['ime_kg'].median():.0f} kg, "
          f"median L {det['L_m'].median():.0f} m, leaving 4 km box {det['leaves_4km_box'].sum()}/"
          f"{len(det)}, touching {cfg['aoi']['mask_size_m'] / 1000:.0f} km edge "
          f"{det['touches_edge'].sum()}/{len(det)}")
    print(df[df["leaves_4km_box"]][["date", "period", "tier", "quality", "ime_inside_4km_kg",
                                    "ime_kg", "max_dist_m", "touches_edge"]].to_string(index=False))
    print(pd.crosstab([df["grp"], df["tier"]], df["quality"]))
    print(df[df["quality"] != "ok"][["date", "period", "tier", "ime_kg", "artefact_frac",
                                     "quality"]].to_string(index=False))


if __name__ == "__main__":
    main()
