# src/mbmp.py
"""MBMP retrieval core (Varon et al. 2021 Eqs. 3-5).

dR_MBSP = (c*R12 - R11) / R11, c from a zero-intercept least-squares fit per date.
dOmega_MBSP solves m_MBSP(dOmega) = dR_MBSP (lookup table, m decreases monotonically).
dOmega_MBMP = dOmega_MBSP(target) - dOmega_MBSP(reference).
"""
import numpy as np
from pyproj import Transformer

from forward_model import amf as path_factor
from utils import s2_aoi_bounds

LUT_GRID = np.round(np.arange(-2.0, 20.0 + 1e-9, 0.01), 4)


def source_distance(cfg, size_m=None):
    """Distance (m) from each AOI pixel centre to the source."""
    xmin, ymin, xmax, ymax = s2_aoi_bounds(cfg, size_m)
    px = cfg["aoi"]["pixel_size_m"]
    to_utm = Transformer.from_crs("EPSG:4326", cfg["aoi"]["crs"], always_xy=True)
    x0, y0 = to_utm.transform(cfg["site"]["lon"], cfg["site"]["lat"])
    n_x, n_y = int((xmax - xmin) / px), int((ymax - ymin) / px)
    x = xmin + (np.arange(n_x) + 0.5) * px
    y = ymax - (np.arange(n_y) + 0.5) * px
    return np.hypot(x[None, :] - x0, y[:, None] - y0)


def fit_c(b11, b12, fit_mask):
    """Zero-intercept least squares for c*R12 ~ R11."""
    return float((b11[fit_mask] * b12[fit_mask]).sum() / (b12[fit_mask] ** 2).sum())


def delta_r(b11, b12, c):
    return (c * b12 - b11) / b11


def lookup_table(model, sat, sza, vza):
    a = path_factor(sza, vza)
    return LUT_GRID, np.array([model.m(sat, d, a, "mbsp") for d in LUT_GRID])


def invert(dr, lut):
    """dOmega for each dR by interpolation; also returns the share of pixels outside the table."""
    grid, m = lut
    outside = float(np.mean((dr > m[0]) | (dr < m[-1])))
    return np.interp(dr, m[::-1], grid[::-1]), outside


def retrieve_pass(b11, b12, fit_mask, model, sat, sza, vza):
    c = fit_c(b11, b12, fit_mask)
    dr = delta_r(b11, b12, c)
    d_omega, outside = invert(dr, lookup_table(model, sat, sza, vza))
    return {"c": c, "dR": dr, "dOmega": d_omega, "outside_lut": outside}


def mol_m2_to_ppb(d_omega, model):
    return d_omega / model.lay["air_mol_m2"].sum() * 1e9
