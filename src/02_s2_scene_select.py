# src/02_s2_scene_select.py
"""Stage 2: Sentinel-2 scene selection.

One row per S2 image on the configured tile: AOI clear fraction (Cloud Score+), geometry,
period (pre/event/post), role (reference/target) and the orbit-matched reference date.
"""
import ee
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd

from utils import OUTPUTS, init_ee, load_config, s2_aoi_ee, s2_collection

PROPS = {
    "SPACECRAFT_NAME": "spacecraft",
    "SENSING_ORBIT_NUMBER": "orbit",
    "PROCESSING_BASELINE": "baseline",
    "CLOUDY_PIXEL_PERCENTAGE": "tile_cloud_pct",
    "MEAN_SOLAR_ZENITH_ANGLE": "sza",
    "MEAN_SOLAR_AZIMUTH_ANGLE": "saa",
    "MEAN_INCIDENCE_ZENITH_ANGLE_B12": "vza_b12",
    "MEAN_INCIDENCE_AZIMUTH_ANGLE_B12": "vaa_b12",
}
TEXT, MUTED = "#191919", "#666666"
CLEAR, REF, CLOUDY = "#257de0", "#f47230", "#9c9c9c"


def scene_features(cfg):
    d, s2cfg = cfg["dates"], cfg["s2"]
    aoi = s2_aoi_ee(cfg)
    proj = ee.Projection(cfg["aoi"]["crs"])
    s2 = s2_collection(cfg, d["search_start"], d["search_end"])
    cs = (ee.ImageCollection(s2cfg["cloud_collection"]).filterBounds(aoi)
          .filterDate(d["search_start"], ee.Date(d["search_end"]).advance(1, "day")))
    joined = ee.ImageCollection(ee.Join.saveFirst("cs").apply(
        s2, cs, ee.Filter.equals(leftField="system:index", rightField="system:index")))

    def feat(img):
        score = ee.Image(img.get("cs")).select(s2cfg["cloud_band"])
        stats = ee.Image.cat([
            score.gte(s2cfg["clear_pixel_threshold"]).rename("aoi_clear_frac"),
            score.rename("aoi_mean_cs"),
        ]).reduceRegion(ee.Reducer.mean(), aoi, cfg["aoi"]["pixel_size_m"], proj)
        return (ee.Feature(None, stats)
                .set(img.toDictionary(list(PROPS)))
                .set({"system_index": img.get("system:index"),
                      "datetime_utc": img.date().format("YYYY-MM-dd HH:mm")}))

    rows = [f["properties"] for f in joined.map(feat).getInfo()["features"]]
    return pd.DataFrame(rows).rename(columns=PROPS)


def label(df, cfg):
    d = cfg["dates"]
    df["date"] = df["datetime_utc"].str[:10]
    df["sat"] = df["spacecraft"].str.replace("Sentinel-", "S")
    df["group"] = df["sat"] + "_" + df["orbit"].astype(int).astype(str)
    df["status"] = (df["aoi_clear_frac"] >= cfg["s2"]["min_clear_fraction"]).map(
        {True: "clear", False: "cloudy"})
    df["period"] = "event"
    df.loc[df["date"] < d["active_start"], "period"] = "pre"
    df.loc[df["date"] > d["active_end"], "period"] = "post"

    refs = d["reference"]["main"]
    df["role"] = "target"
    for group, date in refs.items():
        hit = (df["group"] == group) & (df["date"] == date)
        if hit.sum() != 1:
            raise ValueError(f"Reference {group} {date}: expected 1 image, found {hit.sum()}")
        if df.loc[hit, "status"].iloc[0] != "clear":
            raise ValueError(f"Reference {group} {date} fails the clear-sky rule")
        df.loc[hit, "role"] = "reference"

    ref_rows = df[df["role"] == "reference"].set_index("group")
    df["ref_date"] = df["group"].map(ref_rows["date"])
    df["d_sza_vs_ref"] = (df["sza"] - df["group"].map(ref_rows["sza"])).round(2)
    df["baseline_match"] = (df["baseline"] == df["group"].map(ref_rows["baseline"])).astype(object)
    df.loc[df["role"] == "reference", ["ref_date", "d_sza_vs_ref", "baseline_match"]] = None

    cols = ["date", "datetime_utc", "sat", "orbit", "group", "baseline", "period", "role",
            "status", "aoi_clear_frac", "aoi_mean_cs", "tile_cloud_pct", "sza", "saa",
            "vza_b12", "vaa_b12", "ref_date", "d_sza_vs_ref", "baseline_match", "system_index"]
    return df[cols].sort_values("datetime_utc").reset_index(drop=True)


def plot_timeline(df, cfg, path):
    groups = sorted(df["group"].unique())
    fig, ax = plt.subplots(figsize=(13, 3.6), constrained_layout=True)
    start, end = pd.to_datetime(cfg["dates"]["active_start"]), pd.to_datetime(cfg["dates"]["active_end"])
    ax.axvspan(start, end, color="#efefef", zorder=0)
    ax.text(start + (end - start) / 2, len(groups) - 0.35, "Emission period",
            ha="center", va="bottom", color=MUTED, fontsize=9)
    for y, g in enumerate(groups):
        sub = df[df["group"] == g]
        t = pd.to_datetime(sub["date"])
        clear = (sub["status"] == "clear") & (sub["role"] == "target")
        cloudy = sub["status"] == "cloudy"
        ref = sub["role"] == "reference"
        ax.scatter(t[clear], [y] * clear.sum(), s=40, c=CLEAR, edgecolors="white", linewidths=1,
                   label="Clear target" if y == 0 else None, zorder=3)
        ax.scatter(t[cloudy], [y] * cloudy.sum(), s=40, facecolors="none", edgecolors=CLOUDY,
                   linewidths=1.5, label="Cloudy (< 99% of AOI clear)" if y == 0 else None, zorder=3)
        ax.scatter(t[ref], [y] * ref.sum(), s=110, marker="D", c=REF, edgecolors="white",
                   linewidths=1.5, label="Reference" if y == 0 else None, zorder=4)
    ax.set_yticks(range(len(groups)))
    ax.set_yticklabels([g.replace("_", " orbit ") for g in groups], color=TEXT)
    ax.set_ylim(-0.6, len(groups) - 0.1)
    ax.xaxis.set_major_locator(mdates.MonthLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%b\n%Y"))
    ax.tick_params(axis="x", colors=MUTED, labelsize=8)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.spines["bottom"].set_color(MUTED)
    ax.tick_params(axis="y", length=0)
    ax.legend(loc="upper left", bbox_to_anchor=(1.0, 1.0), frameon=False, fontsize=9)
    ax.set_title("Sentinel-2 passes over the 4 km AOI, tile 32SKA, by satellite and relative orbit",
                 color=TEXT, fontsize=11, loc="left")
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=200)
    plt.close(fig)


def main():
    cfg = load_config()
    init_ee(cfg)
    df = label(scene_features(cfg), cfg)

    table = OUTPUTS / "tables" / "02_scene_table.csv"
    table.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(table, index=False)
    plot_timeline(df, cfg, OUTPUTS / "figures" / "02_scene_timeline.png")

    print(f"{len(df)} images")
    print(pd.crosstab([df["period"], df["role"]], df["status"], margins=True))
    print(df[df["role"] == "reference"][["date", "group", "baseline", "sza", "aoi_clear_frac"]]
          .to_string(index=False))
    ev = df[(df["period"] == "event") & (df["status"] == "clear")]
    print("Clear event targets per group:", ev["group"].value_counts().sort_index().to_dict())
    print("d_sza_vs_ref range (clear event):", ev["d_sza_vs_ref"].min(), "to", ev["d_sza_vs_ref"].max())
    print("Baseline match share (clear event):", round(ev["baseline_match"].mean(), 2))


if __name__ == "__main__":
    main()
