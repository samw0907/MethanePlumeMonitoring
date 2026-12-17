# src/05_rates.py
"""Stage 5: emission rate per date, Q = U_eff * IME / L, with 1-sigma uncertainty.

U_eff = 0.33 U10 + 0.45 (Varon et al. 2021), L = sqrt(mask area), U10 from GEOS-FP (ERA5 as
second product). Uncertainty terms, added in quadrature:
  wind       relative U10 error from the GEOS-FP vs ERA5 spread, propagated through U_eff
  ime_noise  SD of IME from the date's mask placed at plume-free spots of the same scene
  reference  RMS relative rate difference between the main and post-event reference sets
The IME-model (U_eff calibration) error is not included: the paper gives no number.
"""
import importlib

import numpy as np
import pandas as pd
import rasterio
from scipy.ndimage import binary_dilation

from mbmp import source_distance
from utils import OUTPUTS, load_config

masking = importlib.import_module("04_plume_mask")
M_CH4 = masking.M_CH4
N_PLACEMENTS = 200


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


def main():
    cfg = load_config()
    r = cfg["rate"]
    main_tab = pd.read_csv(OUTPUTS / "tables" / "04_plume_masks.csv")
    wind = pd.read_csv(OUTPUTS / "tables" / "05_wind.csv")
    post, _ = masking.process(cfg, folder="wide_postref", save=False)
    df = main_tab.merge(wind[["date", "ws_geosfp", "ws_era5", "dir_to_geosfp", "dir_to_era5"]], on="date")
    df = df.merge(post[["date", "ime_kg", "L_m", "tier"]].rename(
        columns={"ime_kg": "ime_kg_post", "L_m": "L_m_post", "tier": "tier_post"}), on="date", how="left")
    df = df[df["tier"].isin(["detected", "possible"])].copy()

    df["u_eff"] = u_eff(df["ws_geosfp"], r)
    df["q_t_h"] = rate_t_h(df["ime_kg"], df["L_m"], df["ws_geosfp"], r)
    df["q_era5_t_h"] = rate_t_h(df["ime_kg"], df["L_m"], df["ws_era5"], r)
    df["q_post_t_h"] = np.where(df["ime_kg_post"] > 0,
                                rate_t_h(df["ime_kg_post"], df["L_m_post"], df["ws_geosfp"], r), np.nan)

    ev = wind[wind["period"] == "event"]
    lr = np.log(ev["ws_era5"] / ev["ws_geosfp"])
    rel_u10 = float(lr.std() / np.sqrt(2))
    df["err_wind"] = r["ueff_slope"] * rel_u10 * df["ws_geosfp"] / df["u_eff"]

    rng = np.random.default_rng(0)
    noise = [ime_noise(cfg, d, bg, rng) for d, bg in zip(df["date"], df["background_mol_m2"])]
    df["ime_noise_kg"] = [n for n, _ in noise]
    df["ime_noise_n"] = [k for _, k in noise]
    df["err_ime"] = df["ime_noise_kg"] / df["ime_kg"]

    core = (df["period"] == "event") & (df["tier"] == "detected") & (df["quality"] != "flagged")
    rel = (df["q_post_t_h"] / df["q_t_h"] - 1)[core].dropna()
    err_ref = float(np.sqrt(np.mean(rel ** 2)))
    df["err_ref"] = err_ref

    df["err_total"] = np.sqrt(df["err_wind"] ** 2 + df["err_ime"] ** 2 + df["err_ref"] ** 2)
    df["q_sigma_t_h"] = df["q_t_h"] * df["err_total"]
    sigma_diff = np.sqrt(2) * r["ueff_slope"] * rel_u10 * df["ws_geosfp"]
    df["wind_disagreement"] = (u_eff(df["ws_era5"], r) - df["u_eff"]).abs() > 2 * sigma_diff

    cols = ["date", "period", "tier", "quality", "ime_kg", "L_m", "ws_geosfp", "ws_era5", "u_eff",
            "q_t_h", "q_sigma_t_h", "err_total", "err_wind", "err_ime", "err_ref", "ime_noise_kg",
            "ime_noise_n", "q_era5_t_h", "q_post_t_h", "tier_post", "wind_disagreement",
            "leaves_4km_box", "ime_inside_4km_kg"]
    df[cols].round(4).to_csv(OUTPUTS / "tables" / "05_rates.csv", index=False)

    c = df[core]
    print(f"Relative U10 error per product: {rel_u10:.2f}; reference-set term (RMS, n={len(rel)}): "
          f"{err_ref:.2f}; median ref-set difference {rel.median():+.2f}")
    print(f"Detected, non-flagged events (n={len(c)}):")
    print(c[["q_t_h", "q_era5_t_h", "q_post_t_h", "err_wind", "err_ime", "err_total"]]
          .describe(percentiles=[.1, .5, .9]).round(2).to_string())
    print(f"Mean rate {c['q_t_h'].mean():.1f} t/h (ERA5 {c['q_era5_t_h'].mean():.1f}); "
          f"wind disagreement flags {int(c['wind_disagreement'].sum())}; "
          f"IME noise unavailable {int(c['ime_noise_kg'].isna().sum())}; "
          f"post-ref tier detected {int((c['tier_post'] == 'detected').sum())}/{len(c)}")
    print(c.sort_values("q_t_h", ascending=False)[["date", "q_t_h", "q_sigma_t_h", "q_era5_t_h",
          "q_post_t_h", "err_total", "wind_disagreement"]].head(8).round(2).to_string(index=False))


if __name__ == "__main__":
    main()
