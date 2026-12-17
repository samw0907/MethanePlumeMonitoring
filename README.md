<!-- README.md -->
# Methane Plume Detection and Rate Estimation | Hassi Messaoud, Algeria

This repository contains an analysis of a methane point source in the Hassi Messaoud oil field,
Algeria, using Sentinel-2 satellite imagery from September 2019 to September 2020. Methane
plumes are detected in individual Sentinel-2 passes and an emission rate is estimated for each
detection.

The analysis applies an established, peer-reviewed method: the Multi-Band Multi-Pass (MBMP)
retrieval and the Integrated Mass Enhancement (IME) emission-rate model described by Varon et al.
(2021). The site was selected because Varon et al. (2021) published an independent estimate for
the same event, which allows the results to be compared with a published record.

## Summary of results

Of 107 cloud-free Sentinel-2 passes during the emission period (9 October 2019 to 9 August 2020),
73 contain a detected plume and 72 of these give a usable emission rate. The median rate is
9.4 t CH4/h and the mean is 10.1 ± 5.9 t/h (standard deviation across passes). The 1-sigma
uncertainty of an individual rate is typically about 60%. Assuming continuous emission over the
306-day period, the total emission is 74 ± 5 Gg CH4, with a lower limit of 51 Gg if passes
without a detection are treated as zero emission. Varon et al. (2021) report a mean of
9.3 ± 5.5 t/h and a total of 66 Gg for the same event; the difference in mean rate is within
the combined uncertainty. After the emission ended, a flare was visible at the source between
11 and 26 August 2020.

![Emission rate per Sentinel-2 pass](docs/figures/05_rates_timeseries.png)

*Figure 1. Emission rate for each detected pass with 1-sigma uncertainty (GEOS-FP wind). Orange
marks show the rate obtained with ERA5 wind. Ticks at the bottom mark cloud-free passes without
a detection.*

## Site and data

| Item | Value |
|---|---|
| Source location | 31.6585 N, 5.9053 E; surface elevation 172 m |
| Emission period | 9 October 2019 to 9 August 2020 (Varon et al. 2021) |
| Imagery | Sentinel-2A and 2B Level-1C, tile 32SKA, relative orbits 22 and 65 |
| Search period | 1 September 2019 to 30 September 2020 (157 images) |
| Wind data | GEOS-FP 10 m wind (main), ERA5 10 m wind (comparison) |
| Regional data | Sentinel-5P TROPOMI methane, Level 3 |

## Regional screen with TROPOMI

The TROPOMI methane product was examined first over a 3 x 3 degree region around the site, to
test whether the source can be identified at regional scale. The source does not stand out: the
event-period mean at the source lies at the 38th percentile of the region, and the difference
between the event period and the same months of the following year lies at the 86th percentile.
This is consistent with the literature: plumes detected with TROPOMI in 2021 had rates of
8-122 t/h (5th to 95th percentile) and a mean of 44 t/h (Schuit et al. 2023). A source of this size therefore
requires an instrument with finer resolution, such as Sentinel-2 at 20 m.

![TROPOMI regional screen](docs/figures/01_tropomi_screen.png)

*Figure 2. TROPOMI methane anomaly over the region for the event period and the difference from
the following year.*

## Method

### 1. Scene selection

Cloud Score+ (Pasquarella et al. 2023) was used to identify clear pixels. A scene was retained
if at least 99% of the 4 x 4 km area centred on the source was clear. Thin cloud, haze and
cloud shadow alter the two shortwave-infrared bands differently and can either imitate or
obscure a plume. In the emission period, 107 passes were clear and 14 were cloudy.

### 2. Methane retrieval

Methane absorbs more strongly in Sentinel-2 band 12 (2.2 µm) than in band 11 (1.6 µm). The MBMP
method compares the ratio of the two bands in each scene with the same ratio on a plume-free
reference date, which removes most of the variation caused by the surface. One reference date
before the event was used for each combination of satellite and orbit, so that target and
reference scenes have the same viewing direction. On 58 of the 67 dates where this choice
differed from the reference pairing used by Varon et al. (2021), it gave lower noise.

The relation between the band ratio and the methane column was calculated with a layered
Beer-Lambert model using HITRAN2020 absorption lines (Gordon et al. 2022) and the ESA spectral
response functions of bands 11 and 12. The model reproduces the sensitivities published by
Varon et al. (2021) to within 6-10%. The median noise of the retrieved methane enhancement is
0.15 mol/m² per 20 m pixel.

![MBMP retrieval on 20 November 2019](docs/figures/03_mbmp_2019-11-20.png)

*Figure 3. Retrieval for 20 November 2019: true colour, bands 11 and 12, single-pass
retrievals for the target and reference dates, and the MBMP result (bottom right).*

### 3. Plume mask

Following Varon et al. (2021), pixels above the 95th percentile of the scene were selected and
smoothed with a 3 x 3 median filter. In addition, only pixels connected to the source, allowing
gaps of up to 200 m, were kept. Without this rule, plume-free control dates gave a median false
plume mass of about 2,000 kg; with it, the median was zero. The mask was allowed to extend over
an 8 x 8 km area so that large plumes were not cut off at the edge of the 4 x 4 km area. The
threshold and the background were calculated from the central 4 x 4 km area only.

![Plume masks](docs/figures/04_mask_gallery.png)

*Figure 4. Plume masks (orange outline) on a sample of dates. The dashed square marks the central
4 x 4 km area.*

### 4. Detection and quality control

The plume mass (IME) is the sum of the methane enhancement inside the mask after subtraction of
the scene median background. A pass was counted as a detection if the IME exceeded 200 kg. This
threshold was set using plume-free control dates before and after the event, so that the
false-alarm rate could be measured directly. Scenes with broad, haze-like patterns, defined as
more than 25% of the smoothed scene deviating strongly from its median, were flagged and
excluded from the rate statistics.

### 5. Emission rate

The emission rate Q was calculated as Q = U_eff × IME / L, where L is the square root of the
mask area and U_eff = 0.33 U10 + 0.45 m/s is the effective wind speed. This relation was
calibrated by Varon et al. (2021) for Sentinel-2 with the same mask threshold. U10 is the GEOS-FP
10 m wind speed at the time of the pass, as used by Varon et al. (2021). Rates were also
calculated with ERA5 wind to show the sensitivity to the choice of wind data.

### 6. Uncertainty

The 1-sigma uncertainty of each rate combines four terms in quadrature:

| Term | Value | Basis |
|---|---|---|
| Wind speed | 50% of U10 | Common convention for reanalysis wind (Varon et al. 2018; Gorroño et al. 2023) |
| U_eff relation | 15% | Error of the relation against simulated plumes (Gorroño et al. 2023) |
| Plume-mass noise | per date, median 21% | Standard deviation of IME when the mask is placed at 200 plume-free locations in the same scene |
| Reference choice | 41% | Root-mean-square difference from a repeat analysis with post-event reference dates |

## Results and comparison

| Quantity | This analysis | Varon et al. (2021) |
|---|---|---|
| Clear passes / detections | 107 / 73 | 109 / 101 |
| Passes with a rate | 72 | 98 |
| Mean rate (t/h) | 10.1 ± 5.9 | 9.3 ± 5.5 |
| Mean rate, second reference set (t/h) | 10.3 | 10.0 |
| Rate on 20 November 2019 (t/h) | 10.5 ± 7.4 | 8.5 ± 5.7 |
| Range of rates (t/h) | 2.8 to 49.4 | 2.6 to 51.9 |
| Uncertainty per pass (1 sigma) | 49 to 140% | 33 to 86% |
| Total emission (Gg CH4) | 74 ± 5 (lower limit 51) | 66 |
| False alarms on plume-free dates | 1 of 17 | not reported |

![Rate distribution](docs/figures/06_rate_comparison.png)

*Figure 5. Distribution of emission rates compared with the mean and standard deviation reported
by Varon et al. (2021).*

The emission rate was approximately constant at 5-15 t/h throughout the event. The two highest
values (about 25 and 49 t/h) occurred at very low wind speeds, where the wind data are least
reliable; on 5 December 2019, GEOS-FP and ERA5 winds give 49 and 19 t/h for the same plume. Fewer
passes were detected than by Varon et al. (2021) (68% compared with 93%), because the detection
threshold used here is conservative. One of 17 plume-free control dates exceeded the threshold;
the 95% confidence interval of this false-alarm rate is 0.1-29% because the sample is small.
Seven further dates were not used as controls because the flare was burning at the source.

No formal standard currently exists for estimating emissions from satellite plume observations.
NIST IR 8575 (Worden et al. 2025) describes common practices and lists multi-pass band-ratio retrievals and
the IME method among the recognised approaches.

## Limitations

- The detection threshold of 200 kg corresponds to roughly 3-8 t/h, depending on plume size and
  wind speed. This is higher than the 1.1-2.4 t/h reported for Sentinel-2 at this site by
  Gorroño et al. (2023), so some of the 34 passes without a detection may contain smaller
  emissions.
- The U_eff relation was calibrated for the mask of Varon et al. (2021). The source-connection
  rule and the larger mask area used here differ from that mask.
- The forward model is about 8% more sensitive than that of Varon et al. (2021), which may make
  the rates about 8% lower.
- The wind and U_eff uncertainties are published values, not measurements at this site. Wind is
  the largest source of uncertainty, particularly at low wind speed.
- The total emission depends on the assumption made for periods without observations. The two
  values given represent continuous emission and emission only at detected passes.
- UNEP's Methane Alert and Response System reported a gas disposal facility at Hassi Messaoud
  whose emissions stopped in October 2024. Whether it is the same source has not been checked.

## How to run

The analysis requires Python 3, a Google Earth Engine project, and the HITRAN and Sentinel-2
spectral response files in `data/` (see Setup). The scripts are run from the `src/` folder in
the order below. Settings are in `config.yaml`. Outputs are written to `outputs/`, which is not
tracked; the figures in `docs/figures/` are copies.

| Order | Command | Purpose | Approximate time |
|---|---|---|---|
| 0 | `python 00_get_data.py` | Download HITRAN lines and spectral response functions (once) | 1 min |
| 1 | `python 01_tropomi_screen.py` | TROPOMI regional screen | 1 min |
| 2 | `python 02_s2_scene_select.py` | Scene table and clear-sky test | 1 min |
| 3 | `python 03_mbmp_retrieval.py --all` | MBMP retrieval over 4 x 4 km (the first run also builds the forward-model cache, about 15 min) | 4 min |
| 4 | `python 03_mbmp_retrieval.py --wide` | MBMP retrieval over 8 x 8 km for the masks | 3 min |
| 5 | `python 04_plume_mask.py` | Masks, plume mass, detection and quality flags | 1 min |
| 6 | `python 03_mbmp_retrieval.py --wide --ref-set post` | Retrieval with the second reference set | 3 min |
| 7 | `python 05_wind.py` | GEOS-FP and ERA5 wind at each pass | 5 min |
| 8 | `python 05_rates.py` | Emission rates, uncertainty and Figure 1 | 1 min |
| 9 | `python 06_validation.py` | Comparison table, total emission and Figure 5 | under 1 min |

## Setup

The steps below were tested on Windows 11 with Python 3.14. On macOS or Linux, use `python3`
in place of `py` and `.venv/bin/activate` in place of `.venv\Scripts\activate`.

1. Install Python 3 (tested with 3.14) from https://www.python.org/downloads/ and Git from
   https://git-scm.com/downloads.
2. Clone the repository and open a terminal in its folder:
   ```
   git clone https://github.com/samw0907/MethanePlumeMonitoring.git
   cd MethanePlumeMonitoring
   ```
3. Create a virtual environment and install the required packages:
   ```
   py -m venv .venv
   .venv\Scripts\activate
   python -m pip install -r requirements.txt
   ```
4. Create a Google Cloud project for Earth Engine:
   1. Sign in at https://console.cloud.google.com with a Google account.
   2. Create a new project and note its project ID (for example `my-project-123456`).
   3. In the project, open "APIs & Services", search for "Google Earth Engine API" and
      enable it.
   4. Register the project for Earth Engine at https://code.earthengine.google.com/register,
      selecting non-commercial use.
5. Authenticate Earth Engine on this computer. A browser window opens to sign in:
   ```
   earthengine authenticate
   ```
6. Open `config.yaml` and replace the value of `gee: project:` with your project ID.
7. Download the forward-model inputs (HITRAN absorption lines and the ESA Sentinel-2 spectral
   response functions, about 25 MB, under one minute):
   ```
   cd src
   python 00_get_data.py
   ```
8. Run the analysis scripts in the order given in "How to run", from the `src/` folder.

## References

Gordon, I. E., et al. (2022). The HITRAN2020 molecular spectroscopic database. *Journal of
Quantitative Spectroscopy and Radiative Transfer*, 277, 107949.

Gorroño, J., et al. (2023). Understanding the potential of Sentinel-2 for monitoring methane
point emissions. *Atmospheric Measurement Techniques*, 16, 89-107.
https://doi.org/10.5194/amt-16-89-2023

Worden, J., Green, P., Eldering, A., and Sherwin, E. (2025). *Common practices for quantifying
methane emissions from plumes detected by remote sensing*. NIST Interagency Report 8575.
https://doi.org/10.6028/NIST.IR.8575

Pasquarella, V. J., Brown, C. F., Czerwinski, W., and Rucklidge, W. J. (2023). Comprehensive
quality assessment of optical satellite imagery using weakly supervised video learning. In
*Proceedings of the IEEE/CVF Conference on Computer Vision and Pattern Recognition Workshops*,
2125-2135. https://doi.org/10.1109/CVPRW59228.2023.00206

Schuit, B. J., et al. (2023). Automated detection and monitoring of methane super-emitters using
satellite data. *Atmospheric Chemistry and Physics*, 23, 9071-9098.
https://doi.org/10.5194/acp-23-9071-2023

Varon, D. J., et al. (2018). Quantifying methane point sources from fine-scale satellite
observations of atmospheric methane plumes. *Atmospheric Measurement Techniques*, 11, 5673-5686.
https://doi.org/10.5194/amt-11-5673-2018

Varon, D. J., et al. (2021). High-frequency monitoring of anomalous methane point sources with
multispectral Sentinel-2 satellite observations. *Atmospheric Measurement Techniques*, 14,
2771-2785. https://doi.org/10.5194/amt-14-2771-2021
