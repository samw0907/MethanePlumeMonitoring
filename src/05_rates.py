# src/05_rates.py
"""Stage 5: emission rate per date, Q = U_eff * IME / L, with 1-sigma uncertainty.

U_eff = 0.33 U10 + 0.45 (Varon et al. 2021), L = sqrt(mask area), U10 from GEOS-FP (ERA5 as
second product). Rates for detected plumes only. Uncertainty terms (1 sigma), added in quadrature:
  wind       50% on U10 (convention), propagated through U_eff
  ueff       15% U_eff model error (Gorrono et al. 2023)
  ime_noise  SD of IME from the date's mask placed at plume-free spots of the same scene
  reference  RMS relative rate difference between the main and post-fire reference sets
"""
import importlib

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import rasterio
from scipy.ndimage import binary_dilation

from mbmp import source_distance
from utils import OUTPUTS, load_config

masking = importlib.import_module("04_plume_mask")
M_CH4 = masking.M_CH4
N_PLACEMENTS = 200
PRIMARY, SECOND, TEXT, MUTED = "#257de0", "#e0782f", "#191919", "#666666"


def u_eff(u10, r):
    return r["ueff_slope"] * u10 + r["ueff_intercept_m_s"]


def rate_t_h(ime_kg, L_m, u10, r):
    return u_eff(u10, r) * ime_kg / L_m * 3.6


def ime_noise(cfg, date, background, rng):
    """SD of IME with the plume mask moved (and rotated) to plume-free parts of the scene."""
    px, size = cfg["aoi"]["pixel_size_m"], cfg["aoi"]["mask_size_m"]
    with rasterio.open(OUTPUTS / "rasters" / "wide" / f"mbmp_{date}.tif") as src:
        a = src.read(1)
    with rasterio.open(OUTPUTS / "rasters" / "masks" / f"mask_{date}.tif") as src:
        m = src.read(1).astype(bool)
    free = (source_distance(cfg, size) > cfg["masking"]["background_min_dist_m"]) & ~binary_dilation(
        m, masking.disk(int(round(cfg["masking"]["quality"]["plume_buffer_m"] / px))))
    shapes = [np.argwhere(np.rot90(m, k)) for k in range(4)]
    vals = []
    for _ in range(50 * N_PLACEMENTS):
        rc = shapes[rng.integers(4)]
        rc = rc - rc.min(axis=0)
        h, w = rc.max(axis=0) + 1
        if h >= a.shape[0] or w >= a.shape[1]:
            continue
        rr = rc[:, 0] + rng.integers(0, a.shape[0] - h)
        cc = rc[:, 1] + rng.integers(0, a.shape[1] - w)
        if free[rr, cc].all():
            vals.append(float((a[rr, cc] - background).sum() * px * px * M_CH4))
            if len(vals) == N_PLACEMENTS:
                break
    return (float(np.std(vals)) if len(vals) >= 20 else np.nan), len(vals)


def figure(cfg, df, masks, path):
    ev = df[df["period"] == "event"]
    ok, bad = ev[ev["quality"] != "flagged"], ev[ev["quality"] == "flagged"]
    fa = df[df["period"] != "event"]
    t = lambda s: pd.to_datetime(s)
    fig, ax = plt.subplots(figsize=(12, 5.2), constrained_layout=True)
    ax.axvspan(t(cfg["dates"]["flare_start"]), t(cfg["dates"]["flare_end"]), color="#f3d9c4", lw=0)
    ax.text(t(cfg["dates"]["flare_start"]), 75, " flare", color=MUTED, fontsize=9, va="top")
    ax.errorbar(t(ok["date"]), ok["q_t_h"], yerr=ok["q_sigma_t_h"], fmt="o", ms=4.5, color=PRIMARY,
                ecolor=PRIMARY, elinewidth=1, alpha=0.9, label="Rate, GEOS-FP wind (+/- 1 sigma)")
    ax.plot(t(ok["date"]), ok["q_era5_t_h"], "_", ms=9, mew=2, color=SECOND,
            label="Same plume, ERA5 wind")
    ax.plot(t(bad["date"]), bad["q_t_h"], "x", ms=7, mew=1.5, color=MUTED,
            label="Flagged scene (haze), not used")
    ax.plot(t(fa["date"]), fa["q_t_h"], "D", ms=5, mfc="none", mec=MUTED, mew=1.2,
            label="Control date above threshold (false alarm)")
    nd = masks[(masks["period"] != "pre") & (masks["tier"] != "detected")
               & ~masks["date"].between(cfg["dates"]["flare_start"], cfg["dates"]["flare_end"])]
    ax.plot(t(nd["date"]), np.full(len(nd), -1.5), "|", ms=9, mew=1.2, color=MUTED,
            label="Clear pass, no detection")
    ax.axvline(t(cfg["dates"]["active_end"]), color=MUTED, lw=0.8, ls="--")
    ax.set_ylim(-3, 80)
    ax.set_ylabel("Emission rate (t CH4 / h)", color=TEXT)
    ax.tick_params(colors=MUTED)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.legend(frameon=False, fontsize=9, loc="upper center", ncol=2)
    ax.set_title(f"Hassi Messaoud source, Sentinel-2 MBMP + IME: {len(ok)} detected passes, "
                 f"median {ok['q_t_h'].median():.1f} t/h (flagged scene excluded)", loc="left", color=TEXT, fontsize=11)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def main():
    cfg = load_config()
    r = cfg["rate"]
    main_tab = pd.read_csv(OUTPUTS / "tables" / "04_plume_masks.csv")
    wind = pd.read_csv(OUTPUTS / "tables" / "05_wind.csv")
    post, _ = masking.process(cfg, folder="wide_postref", save=False)
    df = main_tab.merge(wind[["date", "ws_geosfp", "ws_era5", "dir_to_geosfp", "dir_to_era5"]], on="date")
    df = df.merge(post[["date", "ime_kg", "L_m", "tier"]].rename(
        columns={"ime_kg": "ime_kg_post", "L_m": "L_m_post", "tier": "tier_post"}), on="date", how="left")
    df = df[df["tier"] == "detected"].copy()

    df["u_eff"] = u_eff(df["ws_geosfp"], r)
    df["q_t_h"] = rate_t_h(df["ime_kg"], df["L_m"], df["ws_geosfp"], r)
    df["q_era5_t_h"] = rate_t_h(df["ime_kg"], df["L_m"], df["ws_era5"], r)
    df["q_post_t_h"] = np.where(df["ime_kg_post"] > 0,
                                rate_t_h(df["ime_kg_post"], df["L_m_post"], df["ws_geosfp"], r), np.nan)

    df["err_wind"] = r["ueff_slope"] * r["wind_error_rel"] * df["ws_geosfp"] / df["u_eff"]
    df["err_ueff"] = r["ueff_error_rel"]

    rng = np.random.default_rng(0)
    noise = [ime_noise(cfg, d, bg, rng) for d, bg in zip(df["date"], df["background_mol_m2"])]
    df["ime_noise_kg"] = [n for n, _ in noise]
    df["ime_noise_n"] = [k for _, k in noise]
    df["err_ime"] = df["ime_noise_kg"] / df["ime_kg"]

    core = (df["period"] == "event") & (df["tier"] == "detected") & (df["quality"] != "flagged")
    rel = (df["q_post_t_h"] / df["q_t_h"] - 1)[core].dropna()
    err_ref = float(np.sqrt(np.mean(rel ** 2)))
    df["err_ref"] = err_ref

    df["err_total"] = np.sqrt(df["err_wind"] ** 2 + df["err_ueff"] ** 2 + df["err_ime"] ** 2
                              + df["err_ref"] ** 2)
    df["q_sigma_t_h"] = df["q_t_h"] * df["err_total"]

    cols = ["date", "period", "tier", "quality", "ime_kg", "L_m", "ws_geosfp", "ws_era5", "u_eff",
            "q_t_h", "q_sigma_t_h", "err_total", "err_wind", "err_ueff", "err_ime", "err_ref",
            "ime_noise_kg", "ime_noise_n", "q_era5_t_h", "q_post_t_h", "tier_post",
            "leaves_4km_box", "ime_inside_4km_kg"]
    df[cols].round(4).to_csv(OUTPUTS / "tables" / "05_rates.csv", index=False)
    figure(cfg, df, main_tab, OUTPUTS / "figures" / "05_rates_timeseries.png")

    c = df[core]
    print(f"Reference-set term (RMS, n={len(rel)}): "
          f"{err_ref:.2f}; median ref-set difference {rel.median():+.2f}")
    print(f"Detected, non-flagged events (n={len(c)}):")
    print(c[["q_t_h", "q_era5_t_h", "q_post_t_h", "err_wind", "err_ime", "err_total"]]
          .describe(percentiles=[.1, .5, .9]).round(2).to_string())
    print(f"Mean rate {c['q_t_h'].mean():.1f} t/h (ERA5 {c['q_era5_t_h'].mean():.1f}); "
          f"IME noise unavailable {int(c['ime_noise_kg'].isna().sum())}; "
          f"post-ref tier detected {int((c['tier_post'] == 'detected').sum())}/{len(c)}")
    print(c.sort_values("q_t_h", ascending=False)[["date", "q_t_h", "q_sigma_t_h", "q_era5_t_h",
          "q_post_t_h", "err_total"]].head(8).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
