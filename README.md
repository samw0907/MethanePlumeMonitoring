<!-- README.md -->
# Methane Plume Detection and Rate Estimation | Hassi Messaoud, Algeria

Detecting a methane super-emitter in Sentinel-2 imagery and estimating how much it emitted,
pass by pass, over a 10-month event in 2019-2020.

This project applies an established, peer-reviewed method: the Multi-Band Multi-Pass (MBMP)
retrieval and Integrated Mass Enhancement (IME) emission rate of Varon et al. (2021). All
processing, choices and checks here are my own. The site was chosen because an independent
published estimate exists for this event, so the results can be checked against it.

![Emission rate per Sentinel-2 pass](docs/figures/05_rates_timeseries.png)

## Summary

- **72 emission-rate estimates** from 107 clear Sentinel-2 passes between October 2019 and
  August 2020, at a single well site in the Hassi Messaoud oil field.
- **Median rate 9.4 t CH4/h** (mean 10.1 ± 5.9), mostly 5-15 t/h, with a 1-sigma uncertainty of
  about 60% per pass.
- **Emissions stop after 9 August 2020**. The source then shows a hot flare for two weeks
  (11-26 August), visible in the shortwave-infrared bands.
- **Event total about 74 ± 5 Gg CH4** (at least 51 Gg if the source was off whenever it was not
  detected).
- **Agreement with the published estimate**: Varon et al. (2021) report 9.3 ± 5.5 t/h and 66 Gg
  for the same event. The means differ by 0.9 combined standard errors.
- **False alarms measured**: 1 of 17 plume-free control dates exceeded the detection threshold.

## Site and event

| | |
|---|---|
| Source | Well site, Hassi Messaoud oil field, Algeria (31.6585 N, 5.9053 E, 172 m) |
| Event | Continuous emission from about October 2019 to August 2020 (Varon et al. 2021) |
| Imagery | Sentinel-2A/B Level-1C, tile 32SKA, two relative orbits (22 and 65) |
| Period searched | 1 Sep 2019 to 30 Sep 2020 (157 images), including plume-free dates before and after |

## Regional screen (TROPOMI)

Before zooming in, I checked whether the source stands out in Sentinel-5P TROPOMI methane
(7 x 5.5 km pixels) over a 3 x 3 degree region. It does not: the event-period mean at the
source is at the 38th percentile of the region, and even the event-minus-later-year difference
is only at the 86th percentile. This is expected. A source of about 10 t/h is below what
TROPOMI can single out against this background; plumes found in TROPOMI data typically average
over 40 t/h (Schuit et al. 2023). TROPOMI is a regional screen; finding and measuring a source
of this size needs a 20 m instrument like Sentinel-2.

![TROPOMI regional screen](docs/figures/01_tropomi_screen.png)

## Method

Six steps, each with the main choice and the reason for it.

**1. Clear-sky scenes.** Cloud Score+ (Pasquarella et al. 2023) per pixel; a scene is used if
at least 99% of the 4 x 4 km area around the source is clear. *Why:* thin cloud, haze and
shadow change the two bands differently and can mimic or hide a plume. Result: 107 clear and
14 cloudy passes in the event period.

**2. Methane retrieval (MBMP).** Methane absorbs more in band 12 (2.2 µm) than in band 11
(1.6 µm). Each scene's band ratio is compared with the same ratio on a plume-free reference
date, which cancels most of the surface pattern. *Choices:* one fixed pre-event reference per
satellite and orbit, so target and reference are seen from the same direction; that lowered
the noise on 58 of 67 dates where it differed from the paper's pairing. The conversion from
band ratio to methane uses my own layered Beer-Lambert model (HITRAN2020 lines, ESA band
responses), which reproduces the paper's published sensitivities within 6-10%. Typical noise:
0.15 mol/m² per 20 m pixel.

![MBMP retrieval, 20 November 2019](docs/figures/03_mbmp_2019-11-20.png)

**3. Plume mask.** Pixels above the scene's 95th percentile, smoothed with a 3 x 3 median
filter (as in the paper), then kept only if they connect to the source through gaps of at
most 200 m. The mask may grow over an 8 x 8 km area; thresholds and background stay on the
central 4 x 4 km. *Why:* without the connection rule, plume-free control dates showed a
median of 2,000 kg of false methane; with it, the median is zero. The wider area stops the
largest plumes being cut off at the edge.

![Plume masks on a sample of dates](docs/figures/04_mask_gallery.png)

**4. Detection and quality.** A pass counts as a detection if the plume mass (IME, after
subtracting the scene's median background) exceeds 200 kg. *Why:* the threshold was set on
plume-free control dates before and after the event, so the false-alarm rate is measured,
not assumed. Scenes with broad haze-like patterns (more than 25% of the smoothed scene far
from its median) are flagged and left out of the rates.

**5. Emission rate (IME).** Q = U_eff x IME / L, with L = √(mask area) and
U_eff = 0.33 U10 + 0.45 m/s, the paper's calibration for Sentinel-2 with this mask threshold.
U10 is the GEOS-FP 10 m wind at the pass time, the paper's wind source; ERA5 is used as a
second wind product to show how much the choice of wind matters.

**6. Uncertainty.** Four 1-sigma terms added in quadrature: wind (50% on U10, the usual
convention for reanalysis wind), the U_eff formula (15%, Gorroño et al. 2023), plume-mass noise
(the date's mask moved to 200 plume-free spots in the same scene), and the choice of reference
(41%, from repeating the analysis with a second, post-event reference set).

## Results

| | This analysis | Varon et al. 2021 |
|---|---|---|
| Clear passes / detections | 107 / 73 (+17 between 100 and 200 kg) | 109 / 101 |
| Passes with a rate | 72 | 98 |
| Mean rate | 10.1 ± 5.9 t/h | 9.3 ± 5.5 t/h |
| Mean rate, second reference set | 10.3 t/h | 10.0 t/h |
| 20 Nov 2019 example | 10.5 ± 7.4 t/h | 8.5 ± 5.7 t/h |
| Range | 2.8 to 49.4 t/h | 2.6 to 51.9 t/h |
| Uncertainty per pass (1 sigma) | 49 to 140% | 33 to 86% |
| Event total | 74 ± 5 Gg (lower limit 51 Gg) | 66 Gg |
| False alarms on plume-free dates | 1 / 17 | not reported |

![Rate distribution compared with the published estimate](docs/figures/06_rate_comparison.png)

The emission is steady at about 10 t/h for ten months. The highest values (about 25 and 49 t/h)
are on near-calm days, when the wind is least certain: on 5 December 2019, GEOS-FP and ERA5 wind
give 49 and 19 t/h for the same plume. The event total multiplies the mean rate by the event's
306 days, assuming the source was always on; counting every non-detection as zero gives the
lower limit.

## Validation

- **Against the published estimate:** mean rates, rates with a second reference set, and the
  example date all agree within uncertainty (table above). I detect fewer passes (68% vs 93%)
  because my detection threshold is deliberately conservative.
- **Plume-free control dates:** 1 false alarm in 17 control dates (95% confidence interval
  0.1-29%, wide because of the small sample). Seven further dates were excluded as controls
  because the flare was burning at the source.
- **No formal standard exists** for satellite plume quantification. The closest is NIST IR 8575
  (2025), a "common practices" document that lists multi-pass band-ratio retrievals and IME as
  recognised approaches.

## Limitations

- The detection threshold (200 kg of methane, roughly 3-8 t/h depending on plume size and wind)
  is higher than published Sentinel-2 detection thresholds at this site (1.1-2.4 t/h; Gorroño et
  al. 2023). Smaller emissions may be among the 34 passes without a detection.
- The rate formula's U_eff was calibrated on the paper's mask; my mask adds the source
  connection rule and the wider area.
- My forward model is about 8% more sensitive than the paper's, so rates may be about 8% low
  relative to the paper's method.
- The 50% wind and 15% U_eff errors are published conventions, not measured at this site.
  Wind is the largest source of error, especially on calm days.
- The event total depends on the assumption about times without an observation; the two
  numbers given bracket that choice.
- In 2024, UNEP's Methane Alert and Response System reported a gas disposal facility at Hassi
  Messaoud whose emissions stopped in October 2024. I have not confirmed whether it is the same
  source.

## How to run

Requires Python 3, a Google Earth Engine project, and the HITRAN and Sentinel-2 band-response
files in `data/`. Full setup steps: see [Setup](#setup).

| Order | Script | What it does | Time |
|---|---|---|---|
| 1 | `src/01_tropomi_screen.py` | TROPOMI regional screen | ~1 min |
| 2 | `src/02_s2_scene_select.py` | Sentinel-2 scene table and clear-sky test | ~1 min |
| 3 | `src/03_mbmp_retrieval.py --all` | MBMP retrieval, 4 x 4 km (first run builds the forward-model cache, ~15 min) | ~4 min |
| 4 | `src/03_mbmp_retrieval.py --wide` | MBMP over 8 x 8 km for the masks | ~3 min |
| 5 | `src/04_plume_mask.py` | Masks, plume mass, detection and quality flags | ~1 min |
| 6 | `src/03_mbmp_retrieval.py --wide --ref-set post` | Second reference set (uncertainty) | ~3 min |
| 7 | `src/05_wind.py` | GEOS-FP and ERA5 wind at each pass | ~5 min |
| 8 | `src/05_rates.py` | Emission rates, uncertainty, time-series figure | ~1 min |
| 9 | `src/06_validation.py` | Comparison table, event total, comparison figure | seconds |

Run each from the `src/` folder. Settings are in `config.yaml`. Outputs go to `outputs/`
(not tracked); the README figures in `docs/figures/` are copies.

## Setup

To be completed.

## References

- Varon, D. J., et al. (2021). High-frequency monitoring of anomalous methane point sources
  with multispectral Sentinel-2 satellite observations. *Atmos. Meas. Tech.*, 14, 2771-2785.
  https://doi.org/10.5194/amt-14-2771-2021
- Varon, D. J., et al. (2018). Quantifying methane point sources from fine-scale satellite
  observations of atmospheric methane plumes. *Atmos. Meas. Tech.*, 11, 5673-5686.
  https://doi.org/10.5194/amt-11-5673-2018
- Gorroño, J., et al. (2023). Understanding the potential of Sentinel-2 for monitoring methane
  point emissions. *Atmos. Meas. Tech.*, 16, 89-107. https://doi.org/10.5194/amt-16-89-2023
- Sherwin, E. D., et al. (2024). Single-blind test of nine methane-sensing satellite systems
  from three continents. *Atmos. Meas. Tech.*, 17, 765-782. https://doi.org/10.5194/amt-17-765-2024
- Schuit, B. J., et al. (2023). Automated detection and monitoring of methane super-emitters
  using satellite data. *Atmos. Chem. Phys.*
- NIST IR 8575 (2025). Common practices for quantifying methane emissions from plumes detected
  by remote sensing. National Institute of Standards and Technology.
- Pasquarella, V. J., et al. (2023). Comprehensive quality assessment of optical satellite
  imagery using weakly supervised video learning. CVPR Workshops (Cloud Score+).
- Gordon, I. E., et al. (2022). The HITRAN2020 molecular spectroscopic database. *J. Quant.
  Spectrosc. Radiat. Transf.*, 277, 107949.
