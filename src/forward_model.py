# src/forward_model.py
"""Layered Beer-Lambert forward model for Sentinel-2 B11/B12 methane retrieval.

Clear sky, absorption only (no scattering or thermal emission), as in Varon et al. 2021.
Light crosses the atmosphere twice, so transmission = exp(-tau * AMF) with
AMF = 1/cos(SZA) + 1/cos(VZA). A methane enhancement dOmega (mol/m2) is added to the
lowest layer (the plume layer).

m_sbmp(dOmega) = T12(Omega + dOmega) / T12(Omega) - 1
m_mbsp(dOmega) = m_sbmp(dOmega) - [T11(Omega + dOmega) / T11(Omega) - 1]
"""
import contextlib
import io
import os
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd

from utils import ROOT

G, M_AIR, R_GAS, N_A = 9.80665, 0.0289644, 8.314462, 6.02214076e23
GASES = ("CH4", "CO2", "H2O")
BANDS = ("B11", "B12")


def us_standard_temperature(z_km):
    """US Standard Atmosphere 1976 temperature (K), 0-71 km."""
    breaks = [(0, 288.15, -6.5), (11, 216.65, 0.0), (20, 216.65, 1.0), (32, 228.65, 2.8),
              (47, 270.65, 0.0), (51, 270.65, -2.8), (71, 214.65, -2.0)]
    z = np.asarray(z_km, dtype=float)
    t = np.empty_like(z)
    for i, (zb, tb, lapse) in enumerate(breaks):
        upper = breaks[i + 1][0] if i + 1 < len(breaks) else np.inf
        sel = (z >= zb) & (z < upper)
        t[sel] = tb + lapse * (z[sel] - zb)
    return t


def layers(fm, surface_m=None, n_layers=None):
    """Layer table: plume layer (lowest plume_layer_m) + equal-pressure layers to top_km."""
    surface_m = fm["surface_elevation_m"] if surface_m is None else surface_m
    n_layers = fm["n_layers"] if n_layers is None else n_layers
    z = np.arange(0.0, fm["top_km"] * 1000 + 1, 1.0)
    t = us_standard_temperature(z / 1000)
    lnp = np.log(101325.0) - np.concatenate([[0], np.cumsum(G * M_AIR / (R_GAS * t[:-1]))])
    p = np.exp(lnp)

    def p_at(zm):
        return np.interp(zm, z, p)

    def z_at(pp):
        return np.interp(-pp, -p, z)

    z_s, z_pl = surface_m, surface_m + fm["plume_layer_m"]
    p_upper = np.linspace(p_at(z_pl), p_at(fm["top_km"] * 1000), n_layers)
    p_lev = np.concatenate([[p_at(z_s)], p_upper])
    z_lev = np.concatenate([[z_s], z_at(p_upper)])
    z_lev[-1] = fm["top_km"] * 1000

    p_mid = np.sqrt(p_lev[:-1] * p_lev[1:])
    z_mid = z_at(p_mid)
    air = (p_lev[:-1] - p_lev[1:]) / (G * M_AIR)
    h = fm["h2o_scale_height_km"] * 1000
    h2o_shape = np.exp(-z_lev[:-1] / h) - np.exp(-z_lev[1:] / h)
    h2o = h2o_shape / h2o_shape.sum() * fm["h2o_column_kg_m2"] / 0.018015
    return pd.DataFrame({
        "z_bot_m": z_lev[:-1], "z_top_m": z_lev[1:], "p_atm": p_mid / 101325.0,
        "T_K": us_standard_temperature(z_mid / 1000), "air_mol_m2": air,
        "CH4_mol_m2": air * fm["ch4_ppb"] * 1e-9, "CO2_mol_m2": air * fm["co2_ppm"] * 1e-6,
        "H2O_mol_m2": h2o,
    })


def _init_worker(hitran_dir):
    import hapi
    with contextlib.redirect_stdout(io.StringIO()):
        hapi.db_begin(str(hitran_dir))


def _sigma(args):
    """Cross-section (cm2/molecule) of one gas in one band for one layer."""
    import hapi
    gas, band, p_atm, t_k, wn_range, step = args
    with contextlib.redirect_stdout(io.StringIO()):
        _, k = hapi.absorptionCoefficient_Voigt(
            SourceTables=f"{gas}_{band.lower()}", Environment={"p": p_atm, "T": t_k},
            WavenumberRange=wn_range, WavenumberStep=step, HITRAN_units=True,
            Diluent={"air": 1.0})
    return k.astype(np.float32)


def cross_sections(fm, lay, tag, workers=12):
    """sigma[band][gas] arrays (n_layers, n_wn), cached as npz."""
    cache = ROOT / fm["cache_dir"] / f"sigma_{tag}.npz"
    if cache.exists():
        d = np.load(cache)
        return {b: {g: d[f"{b}_{g}"] for g in GASES} for b in BANDS}, \
            {b: d[f"{b}_wn"] for b in BANDS}
    cache.parent.mkdir(parents=True, exist_ok=True)
    step, out, wn = fm["wn_step_cm1"], {}, {}
    jobs = [(g, b, row.p_atm, row.T_K, fm["band_wn_cm1"][b], step)
            for b in BANDS for g in GASES for row in lay.itertuples()]
    with ProcessPoolExecutor(workers, initializer=_init_worker,
                             initargs=(ROOT / fm["hitran_dir"],)) as ex:
        results = list(ex.map(_sigma, jobs))
    n = len(lay)
    for i, b in enumerate(BANDS):
        lo, hi = fm["band_wn_cm1"][b]
        wn[b] = np.arange(lo, hi + step / 2, step)
        out[b] = {}
        for j, g in enumerate(GASES):
            block = results[(i * len(GASES) + j) * n:(i * len(GASES) + j + 1) * n]
            out[b][g] = np.stack([s[:len(wn[b])] for s in block])
    np.savez_compressed(cache, **{f"{b}_{g}": out[b][g] for b in BANDS for g in GASES},
                        **{f"{b}_wn": wn[b] for b in BANDS})
    return out, wn


def band_weights(fm, wn, sat, band):
    """SRF x dlambda/dnu on the wavenumber grid (flat solar spectrum per wavelength)."""
    srf = pd.read_csv(ROOT / fm["srf_file"])
    lam = 1e7 / wn
    w = np.interp(lam, srf["wl_nm"], srf[f"{sat}_{band}"], left=0, right=0) * 1e7 / wn**2
    return w / w.sum()


class ForwardModel:
    def __init__(self, fm, surface_m=None, n_layers=None):
        self.fm = fm
        self.lay = layers(fm, surface_m, n_layers)
        tag = f"z{int(round(self.lay.z_bot_m[0]))}_L{len(self.lay)}"
        sigma, self.wn = cross_sections(fm, self.lay, tag)
        to_cm2 = N_A / 1e4
        self.tau_bg, self.sigma_plume, self.tau_ch4 = {}, {}, {}
        for b in BANDS:
            self.tau_ch4[b] = (sigma[b]["CH4"].astype(np.float64)
                               * self.lay["CH4_mol_m2"].to_numpy()[:, None]).sum(0) * to_cm2
            self.tau_bg[b] = sum((sigma[b][g].astype(np.float64)
                                  * self.lay[f"{g}_mol_m2"].to_numpy()[:, None]).sum(0)
                                 * to_cm2 for g in GASES)
            self.sigma_plume[b] = sigma[b]["CH4"][0].astype(np.float64) * to_cm2

        self._w = {}

    def background_column(self):
        return float(self.lay["CH4_mol_m2"].sum())

    def transmission(self, sat, band, d_omega, amf, whole_profile=False):
        """Band transmission with dOmega (mol/m2) added to the plume layer, or, if
        whole_profile, spread over the CH4 profile in proportion to its shape."""
        if (sat, band) not in self._w:
            self._w[(sat, band)] = band_weights(self.fm, self.wn[band], sat, band)
        w = self._w[(sat, band)]
        if whole_profile:
            extra = self.tau_ch4[band] * d_omega / self.background_column()
        else:
            extra = self.sigma_plume[band] * d_omega
        return float((w * np.exp(-(self.tau_bg[band] + extra) * amf)).sum())

    def m(self, sat, d_omega, amf, kind="mbsp", whole_profile=False):
        rel = {b: self.transmission(sat, b, d_omega, amf, whole_profile)
               / self.transmission(sat, b, 0.0, amf) - 1 for b in BANDS}
        return rel["B12"] if kind == "sbmp" else rel["B12"] - rel["B11"]


def amf(sza_deg, vza_deg):
    return 1 / np.cos(np.radians(sza_deg)) + 1 / np.cos(np.radians(vza_deg))


PAPER_SENSITIVITY = {("S2A", "mbsp"): -0.029, ("S2B", "mbsp"): -0.022,
                     ("S2A", "sbmp"): -0.035, ("S2B", "sbmp"): -0.027}


def validate(fm):
    """Doubled column (+0.65 mol/m2), SZA 40, VZA 0, sea level, vs Varon et al. 2021 Sect. 3.1-3.2.

    'whole profile' is the paper-comparable test; 'plume layer' is the retrieval setting.
    """
    rows = []
    for n in (fm["n_layers"], 100):
        model = ForwardModel(fm, surface_m=0, n_layers=n)
        for whole, setup in ((True, "whole profile"), (False, "plume layer")):
            for (sat, kind), paper in PAPER_SENSITIVITY.items():
                ours = model.m(sat, 0.65, amf(40, 0), kind, whole_profile=whole)
                rows.append({"layers": n, "setup": setup, "sat": sat, "kind": kind,
                             "ours": round(ours, 4), "paper": paper,
                             "diff_pct": round(100 * (ours - paper) / abs(paper), 1)})
    return pd.DataFrame(rows)


if __name__ == "__main__":
    import time
    from utils import load_config
    cfg = load_config()
    t0 = time.time()
    print(validate(cfg["forward_model"]).to_string(index=False))
    print(f"{time.time() - t0:.0f} s")
