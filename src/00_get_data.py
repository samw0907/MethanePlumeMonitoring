# src/00_get_data.py
"""Download the inputs of the forward model that are not in the repository.

1. HITRAN2020 absorption lines for CH4, CO2 and H2O in the band 11 and band 12 ranges
   (via the hitran-api package; no account needed).
2. ESA Sentinel-2 spectral response functions v4.0 (spreadsheet), from which bands 11 and 12
   of Sentinel-2A and 2B are written to a CSV.

Usage: python 00_get_data.py [output_folder]   (default: the data/ folder of the repository)
"""
import contextlib
import io
import sys
import urllib.request
from pathlib import Path

import pandas as pd

from utils import DATA

SRF_URL = ("https://sentiwiki.copernicus.eu/__attachments/"
           "a_ece6183b6698587e7ecd9804974bece3d82e39e151aa5aeca9d8fd95e1f1558c/"
           "COPE-GSEG-EOPG-TN-15-0007%20-%20Sentinel-2%20Spectral%20Response%20Functions%202024%20-%204.0.xlsx")
HITRAN_ISOTOPOLOGUES = {"H2O": [1, 2, 3], "CO2": [7, 8, 9], "CH4": [32, 33, 34]}
HITRAN_RANGES_CM1 = {"b12": (4200, 4900), "b11": (5900, 6500)}


def get_hitran(folder):
    import hapi
    folder.mkdir(parents=True, exist_ok=True)
    with contextlib.redirect_stdout(io.StringIO()):
        hapi.db_begin(str(folder))
    for band, (lo, hi) in HITRAN_RANGES_CM1.items():
        for gas, iso in HITRAN_ISOTOPOLOGUES.items():
            name = f"{gas}_{band}"
            if (folder / f"{name}.data").exists():
                continue
            with contextlib.redirect_stdout(io.StringIO()):
                hapi.fetch_by_ids(name, iso, lo, hi)
            print(f"HITRAN {name}: done")


def get_srf(folder):
    folder.mkdir(parents=True, exist_ok=True)
    xlsx = folder / "S2_SRF_v4.0.xlsx"
    if not xlsx.exists():
        urllib.request.urlretrieve(SRF_URL, xlsx)
    cols = {}
    for sat in ("S2A", "S2B"):
        sheet = pd.read_excel(xlsx, sheet_name=f"Spectral Responses ({sat})")
        sheet = sheet[(sheet["SR_WL"] >= 1450) & (sheet["SR_WL"] <= 2450)]
        cols["wl_nm"] = sheet["SR_WL"].astype(int).to_numpy()
        for band in ("B11", "B12"):
            cols[f"{sat}_{band}"] = sheet[f"{sat}_SR_AV_{band}"].fillna(0).to_numpy()
    pd.DataFrame(cols).to_csv(folder / "srf_b11_b12.csv", index=False)
    print("SRF bands 11 and 12: done")


def main():
    root = Path(sys.argv[1]) if len(sys.argv) > 1 else DATA
    get_srf(root / "srf")
    get_hitran(root / "hitran")


if __name__ == "__main__":
    main()
