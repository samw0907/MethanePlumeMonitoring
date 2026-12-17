# src/03_mbmp_retrieval.py
"""Stage 3: MBMP methane retrieval per date.

Usage:
  python 03_mbmp_retrieval.py --date 2019-11-20   one date: figure + reference comparison
  python 03_mbmp_retrieval.py --all               every clear target, both reference sets
  python 03_mbmp_retrieval.py --wide              orbit-matched, over aoi.mask_size_m (for masks)
  python 03_mbmp_retrieval.py --wide --ref-set post   event dates vs post-event refs (uncertainty)
"""
import argparse
from concurrent.futures import ThreadPoolExecutor

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from matplotlib.colors import LinearSegmentedColormap
from rasterio.transform import from_origin

from forward_model import ForwardModel
from mbmp import mol_m2_to_ppb, retrieve_pass, source_distance
from utils import OUTPUTS, fetch_s2_bands, init_ee, inner_box, load_config, s2_aoi_bounds

DIVERGING = ["#0e3d7e", "#257de0", "#efefef", "#ec4647", "#8c1c1d"]
TEXT, MUTED = "#191919", "#666666"


def scene_table():
    return pd.read_csv(OUTPUTS / "tables" / "02_scene_table.csv", dtype={"baseline": str})


def row_for(st, date, group=None):
    sel = st[st["date"] == date]
    if group:
        sel = sel[sel["group"] == group]
    if len(sel) != 1:
        raise ValueError(f"{date} {group}: expected 1 scene, found {len(sel)}")
    return sel.iloc[0]


def single_pass(cfg, model, row, fit_mask):
    b = fetch_s2_bands(cfg, row["system_index"])
    out = retrieve_pass(b["B11"], b["B12"], fit_mask, model, row["sat"], row["sza"], row["vza_b12"])
    out.update(B11=b["B11"], B12=b["B12"])
    return out


def precision(d_omega, background):
    v = d_omega[background]
    med = float(np.median(v))
    return {"sd": float(v.std()), "robust_sd": float(1.4826 * np.median(np.abs(v - med))),
            "offset": med}


def save_cog(arr, cfg, path, size_m=None):
    xmin, ymin, xmax, ymax = s2_aoi_bounds(cfg, size_m)
    px = cfg["aoi"]["pixel_size_m"]
    path.parent.mkdir(parents=True, exist_ok=True)
    with rasterio.open(path, "w", driver="COG", width=arr.shape[1], height=arr.shape[0], count=1,
                       dtype="float32", crs=cfg["aoi"]["crs"], nodata=np.nan,
                       transform=from_origin(xmin, ymax, px, px), compress="deflate") as dst:
        dst.write(arr.astype("float32"), 1)
        dst.set_band_description(1, "dOmega_MBMP_mol_m2")


def plot_date(cfg, model, date, tgt, ref, mbmp, rgb, stats, path):
    xmin, ymin, xmax, ymax = s2_aoi_bounds(cfg)
    dist = source_distance(cfg)
    r0, c0 = np.unravel_index(np.argmin(dist), dist.shape)
    px = cfg["aoi"]["pixel_size_m"] / 1000
    half = dist.shape[0] * px / 2
    extent = [-half, half, -half, half]
    sx, sy = (c0 + 0.5) * px - half, half - (r0 + 0.5) * px

    lim = float(np.ceil(4 * stats["robust_sd"] * 10) / 10)
    cmap = LinearSegmentedColormap.from_list("div", DIVERGING)
    panels = [
        ("(a) True colour", rgb, None),
        ("(b) B11 reflectance", tgt["B11"], "gray"),
        ("(c) B12 reflectance", tgt["B12"], "gray"),
        (f"(d) Single pass, target {date}", tgt["dOmega"], cmap),
        (f"(e) Single pass, reference {ref['date']}", ref["dOmega"], cmap),
        ("(f) MBMP = (d) - (e)", mbmp, cmap),
    ]
    fig, axes = plt.subplots(2, 3, figsize=(14, 9.4), constrained_layout=True)
    for ax, (title, a, cm) in zip(axes.ravel(), panels):
        if cm is None:
            ax.imshow(a, extent=extent)
        elif cm == "gray":
            ax.imshow(a, extent=extent, cmap="gray")
        else:
            im = ax.imshow(a, extent=extent, cmap=cm, vmin=-lim, vmax=lim, interpolation="nearest")
        ax.plot(sx, sy, marker="o", ms=10, mfc="none", mec="#ffffff", mew=3)
        ax.plot(sx, sy, marker="o", ms=10, mfc="none", mec=TEXT, mew=1.5)
        ax.set_title(title, color=TEXT, fontsize=11, loc="left")
        ax.tick_params(colors=MUTED, labelsize=8)
    for ax in axes[1]:
        ax.set_xlabel("km east of source", color=MUTED)
    for ax in axes[:, 0]:
        ax.set_ylabel("km north of source", color=MUTED)
    cb = fig.colorbar(im, ax=axes[1], shrink=0.9, pad=0.01)
    cb.set_label("Methane enhancement dOmega (mol/m2)", color=TEXT)
    air = model.lay["air_mol_m2"].sum()
    sec = cb.ax.secondary_yaxis("left", functions=(lambda v: v / air * 1e9, lambda p: p * air / 1e9))
    sec.set_ylabel("ppb", color=MUTED)
    sec.tick_params(colors=MUTED, labelsize=8)
    cb.ax.tick_params(colors=MUTED)
    fig.suptitle(f"Sentinel-2 MBMP retrieval, Hassi Messaoud, {date} ({tgt['sat']} orbit {tgt['orbit']}). "
                 f"Precision {stats['robust_sd']:.2f} mol/m2; circle: source",
                 color=TEXT, fontsize=11)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=170)
    plt.close(fig)


def true_colour(cfg, system_index):
    b = fetch_s2_bands(cfg, system_index, ("B4", "B3", "B2"))
    chans = []
    for k in ("B4", "B3", "B2"):
        lo, hi = np.percentile(b[k], [1, 99])
        chans.append(np.clip((b[k] - lo) / (hi - lo), 0, 1))
    return np.dstack(chans) ** 0.8


def run_date(cfg, model, st, date, ref_date=None):
    tgt_row = row_for(st, date)
    ref_row = row_for(st, ref_date or tgt_row["ref_date"],
                      None if ref_date else tgt_row["group"])
    dist = source_distance(cfg)
    fit_mask = dist > cfg["retrieval"]["c_fit_exclude_radius_m"]
    tgt = single_pass(cfg, model, tgt_row, fit_mask)
    ref = single_pass(cfg, model, ref_row, fit_mask)
    tgt.update(sat=tgt_row["sat"], orbit=int(tgt_row["orbit"]))
    ref.update(date=ref_row["date"], group=ref_row["group"])
    mbmp = tgt["dOmega"] - ref["dOmega"]
    return tgt_row, tgt, ref, mbmp, precision(mbmp, fit_mask)


def run_all(cfg, model, st):
    """Every clear target against its orbit-matched reference and the paper's reference."""
    dist = source_distance(cfg)
    fit_mask = dist > cfg["retrieval"]["c_fit_exclude_radius_m"]
    targets = st[(st["status"] == "clear") & (st["role"] == "target")]
    paper = cfg["dates"]["reference"]["paper_main"]
    ref_rows = {d: row_for(st, d) for d in set(targets["ref_date"]) | set(paper.values())}
    needed = list(targets.itertuples()) + [r for r in ref_rows.values()]

    with ThreadPoolExecutor(8) as ex:
        bands = dict(zip([r.system_index for r in needed],
                         ex.map(lambda r: fetch_s2_bands(cfg, r.system_index), needed)))

    def single(r):
        b = bands[r.system_index]
        return retrieve_pass(b["B11"], b["B12"], fit_mask, model, r.sat, r.sza, r.vza_b12)

    refs = {d: single(r) for d, r in ref_rows.items()}
    rows = []
    for t in targets.itertuples():
        tgt = single(t)
        rec = {"date": t.date, "group": t.group, "period": t.period, "sat": t.sat,
               "orbit": t.orbit, "sza": t.sza, "d_sza_vs_ref": t.d_sza_vs_ref,
               "baseline_match": t.baseline_match, "c": round(tgt["c"], 5),
               "outside_lut": tgt["outside_lut"]}
        for label, ref_date, folder in (("", t.ref_date, ""), ("_paper", paper[t.sat], "paper_ref")):
            mbmp = tgt["dOmega"] - refs[ref_date]["dOmega"]
            s = precision(mbmp, fit_mask)
            rec.update({f"ref_date{label}": ref_date, f"sd{label}": round(s["sd"], 4),
                        f"robust_sd{label}": round(s["robust_sd"], 4),
                        f"offset{label}": round(s["offset"], 4),
                        f"mean_500m{label}": round(float(mbmp[dist <= 500].mean()), 4)})
            out = OUTPUTS / "rasters" / folder / f"mbmp_{t.date}.tif"
            save_cog(mbmp, cfg, out)
        rows.append(rec)
    df = pd.DataFrame(rows)
    df.to_csv(OUTPUTS / "tables" / "03_retrieval_summary.csv", index=False)
    return df


def run_wide(cfg, model, st, ref_set="main"):
    """Orbit-matched MBMP over the wider mask area. c is fitted on the central box only, so with
    the main references the central box is identical to the --all rasters (checked here).
    ref_set "post": second reference set (post-event), event dates only, for the uncertainty."""
    size = cfg["aoi"]["mask_size_m"]
    inner = inner_box(cfg, size)
    fit_mask = inner & (source_distance(cfg, size) > cfg["retrieval"]["c_fit_exclude_radius_m"])
    targets = st[(st["status"] == "clear") & (st["role"] == "target")].copy()
    if ref_set == "post":
        targets = targets[targets["period"] == "event"]
        targets["ref_date"] = targets["group"].map(cfg["dates"]["reference"]["post"])
    folder = "wide" if ref_set == "main" else f"wide_{ref_set}ref"
    ref_rows = {d: row_for(st, d) for d in set(targets["ref_date"])}
    needed = list(targets.itertuples()) + list(ref_rows.values())
    with ThreadPoolExecutor(8) as ex:
        bands = dict(zip([r.system_index for r in needed],
                         ex.map(lambda r: fetch_s2_bands(cfg, r.system_index, size_m=size), needed)))

    def single(r):
        b = bands[r.system_index]
        return retrieve_pass(b["B11"], b["B12"], fit_mask, model, r.sat, r.sza, r.vza_b12)

    refs = {d: single(r) for d, r in ref_rows.items()}
    n = int(cfg["aoi"]["size_m"] / cfg["aoi"]["pixel_size_m"])
    max_diff = 0.0
    for t in targets.itertuples():
        mbmp = single(t)["dOmega"] - refs[t.ref_date]["dOmega"]
        save_cog(mbmp, cfg, OUTPUTS / "rasters" / folder / f"mbmp_{t.date}.tif", size)
        if ref_set == "main":
            with rasterio.open(OUTPUTS / "rasters" / f"mbmp_{t.date}.tif") as src:
                max_diff = max(max_diff, float(np.abs(mbmp[inner].reshape(n, n) - src.read(1)).max()))
    return len(targets), max_diff


def main():
    p = argparse.ArgumentParser()
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--date")
    g.add_argument("--all", action="store_true")
    g.add_argument("--wide", action="store_true")
    p.add_argument("--ref-set", default="main", choices=["main", "post"])
    args = p.parse_args()

    cfg = load_config()
    init_ee(cfg)
    model = ForwardModel(cfg["forward_model"])
    st = scene_table()

    if args.wide:
        n, diff = run_wide(cfg, model, st, args.ref_set)
        print(f"{n} dates retrieved over {cfg['aoi']['mask_size_m'] / 1000:.0f} km ({args.ref_set} refs)"
              + (f"; max difference from 4 km rasters in the central box {diff:.2e} mol/m2"
                 if args.ref_set == "main" else ""))
        return

    if args.all:
        df = run_all(cfg, model, st)
        print(f"{len(df)} dates retrieved")
        print(df.groupby("period")[["robust_sd", "sd", "offset", "mean_500m"]].median().round(3))
        return

    tgt_row, tgt, ref, mbmp, stats = run_date(cfg, model, st, args.date)
    save_cog(mbmp, cfg, OUTPUTS / "rasters" / f"mbmp_{args.date}.tif")
    rgb = true_colour(cfg, tgt_row["system_index"])
    plot_date(cfg, model, args.date, tgt, ref, mbmp, rgb, stats,
              OUTPUTS / "figures" / f"03_mbmp_{args.date}.png")

    print(f"Target {args.date} {tgt_row['group']}  c={tgt['c']:.4f}  ref {ref['date']} c={ref['c']:.4f}")
    print(f"MBMP (orbit-matched ref {ref['date']}): SD {stats['sd']:.3f}, robust SD "
          f"{stats['robust_sd']:.3f}, offset {stats['offset']:+.3f} mol/m2 "
          f"({mol_m2_to_ppb(stats['robust_sd'], model):.0f} ppb)")

    paper_ref = cfg["dates"]["reference"]["paper_main"][tgt_row["sat"]]
    if paper_ref != ref["date"]:
        _, _, ref_p, mbmp_p, stats_p = run_date(cfg, model, st, args.date, ref_date=paper_ref)
        print(f"MBMP (paper ref {paper_ref}, {ref_p['group']}): SD {stats_p['sd']:.3f}, robust SD "
              f"{stats_p['robust_sd']:.3f}, offset {stats_p['offset']:+.3f} mol/m2")


if __name__ == "__main__":
    main()
