# src/06_validation.py
"""Stage 6: comparison with the published estimate (Varon et al. 2021) and event total.

Summary-level comparison only (the paper gives per-date rates only as figure points).
Event total: mean detected rate x event duration (paper's convention), and a lower limit
with non-detections counted as zero.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from utils import OUTPUTS, load_config

PRIMARY, TEXT, MUTED, BAND = "#257de0", "#191919", "#666666", "#d9d9d9"


def main():
    cfg = load_config()
    pub, dates = cfg["published_estimates"], cfg["dates"]
    rates = pd.read_csv(OUTPUTS / "tables" / "05_rates.csv")
    masks = pd.read_csv(OUTPUTS / "tables" / "04_plume_masks.csv")

    ev = masks[masks["period"] == "event"]
    usable = ev[ev["quality"] != "flagged"]
    core = rates[(rates["period"] == "event") & (rates["quality"] != "flagged")]
    controls = masks[masks["grp"] == "control"]
    q = core["q_t_h"]
    hours = ((pd.Timestamp(dates["active_end"]) - pd.Timestamp(dates["active_start"])).days + 1) * 24
    se = q.std() / np.sqrt(len(q))
    pr = pub["rates_t_per_h"]
    se_paper = pr["sd_main_ref"] / np.sqrt(pub["passes"]["rated"])
    z = (q.mean() - pr["mean_main_ref"]) / np.hypot(se, se_paper)
    ex = core[core["date"] == pub["example_plume"]["date"]].iloc[0]
    post = core["q_post_t_h"].dropna()
    total, lower = q.mean() * hours / 1e3, q.sum() / len(usable) * hours / 1e3

    rows = [
        ("Clear passes in event period", len(ev), pub["passes"]["cloud_free"], ""),
        ("Detections", f"{(ev['tier'] == 'detected').sum()} (+{(ev['tier'] == 'possible').sum()} possible)",
         pub["passes"]["detections"], "ours: IME > 200 kg, set on plume-free controls"),
        ("Passes with a rate", len(q), pub["passes"]["rated"], "both drop scenes with artefacts"),
        ("False alarms on plume-free controls", f"{(controls['tier'] == 'detected').sum()}/{len(controls)}",
         "not reported", ""),
        ("Mean rate, main references (t/h)", f"{q.mean():.1f} +/- {q.std():.1f} (SD)",
         f"{pr['mean_main_ref']} +/- {pr['sd_main_ref']}", f"difference {z:.1f} combined standard errors"),
        ("Mean rate, second reference set (t/h)", f"{post.mean():.1f}", pr["mean_check_ref"],
         "ours: post-flare dates; paper: Sep 2020"),
        ("Range (t/h)", f"{q.min():.1f} to {q.max():.1f}",
         f"{pr['min']} to {pr['max_abstract']} (or {pr['max_text']})", "paper's maximum differs between abstract and text"),
        (f"Rate on {ex['date']} (t/h)", f"{ex['q_t_h']:.1f} +/- {ex['q_sigma_t_h']:.1f}",
         f"{pub['example_plume']['rate_t_per_h']} +/- {pub['example_plume']['sd_t_per_h']}", ""),
        ("1-sigma uncertainty per pass (%)", f"{100 * core['err_total'].min():.0f} to {100 * core['err_total'].max():.0f}",
         f"{pr['uncertainty_1sigma_pct'][0]} to {pr['uncertainty_1sigma_pct'][1]}", "ours: wind 50%, U_eff 15%, IME noise, reference"),
        ("Event total (Gg CH4)", f"{total:.0f} +/- {se * hours / 1e3:.0f}", pub["total_emission_gg"],
         "mean detected rate x 306 days (source assumed always on)"),
        ("Event total, non-detections as zero (Gg)", f"{lower:.0f}", "not given", "lower limit"),
    ]
    table = pd.DataFrame(rows, columns=["metric", "this_analysis", "varon_2021", "note"])
    table.to_csv(OUTPUTS / "tables" / "06_comparison.csv", index=False)
    print(table.to_string(index=False))

    fig, ax = plt.subplots(figsize=(9, 4.8), constrained_layout=True)
    lo, hi = pr["mean_main_ref"] - pr["sd_main_ref"], pr["mean_main_ref"] + pr["sd_main_ref"]
    ax.axvspan(lo, hi, color=BAND, lw=0, label=f"Varon et al. 2021: mean +/- SD ({pr['mean_main_ref']} +/- {pr['sd_main_ref']} t/h)")
    ax.axvline(pr["mean_main_ref"], color=MUTED, lw=1.5)
    ax.hist(q, bins=np.arange(0, 52, 2), color=PRIMARY, edgecolor="#ffffff", linewidth=1,
            label=f"This analysis: {len(q)} passes")
    ax.axvline(q.mean(), color=TEXT, lw=1.5, ls="--", label=f"This analysis: mean {q.mean():.1f} t/h")
    ax.set_xlabel("Emission rate per pass (t CH4 / h)", color=TEXT)
    ax.set_ylabel("Number of passes", color=TEXT)
    ax.tick_params(colors=MUTED)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=9)
    ax.set_title(f"Event total: {total:.0f} Gg (Varon et al. 2021: {pub['total_emission_gg']} Gg); "
                 f"at least {lower:.0f} Gg if non-detections were zero", loc="left", color=TEXT, fontsize=10)
    fig.savefig(OUTPUTS / "figures" / "06_rate_comparison.png", dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    main()
