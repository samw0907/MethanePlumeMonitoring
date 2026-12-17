<!-- CLAUDE.md -->
# Methane Plume Detection and Rate Estimation | Hassi Messaoud, Algeria

Standalone analysis of a methane super-emitter at Hassi Messaoud, Algeria: Sentinel-5P
TROPOMI regional screen, then Sentinel-2 plume detection (Multi-Band Multi-Pass) and emission
rate estimation (IME), with a time series over the 2019-2020 event. Full plan:
METHANE_PLUME_PROJECT_PLAN.md (gitignored).

## Framing (agreed 11 Dec 2026)

- The project presents its own analysis and findings. It is not framed as a reproduction.
- Varon et al. 2021 (AMT 14, 2771-2785, https://doi.org/10.5194/amt-14-2771-2021) is cited as
  (1) the method source, in Methods, and (2) an independent published estimate for the same
  event, in Validation. Matching it is supporting evidence, not the headline.
- State once, honestly, that the site was chosen because an independent published record
  exists to validate against. Never imply we found the source or invented the method.
- README wording: "applies an established, peer-reviewed method"; no "we reproduced" language.
- Our decisions are our own (e.g. reference dates are chosen by our criteria in Stage 2; the
  paper's dates are one option, not the default).

## Working agreement

- Sam wants to understand every step. Work one stage at a time, together. Do not jump ahead.
- Before any key decision (method choice, threshold, dataset, parameter), stop and give
  Sam 2-3 options with pros and cons and a recommendation. Sam makes the choice.
- Explain what each stage does and why before writing the code for it.
- Before anything risky (deleting data, overwriting outputs, large downloads, quota-heavy
  GEE exports), stop and explain the risk in detail. Wait for a go-ahead.
- No emojis. Use comments sparingly, only where they're really needed. Put a file path
  comment at the top of each file.
- Keep progress in this file, updated at the end of each stage.
- Warn Sam when context is getting close to full, and update this file before that point.
- Windows machine: use `python -m pip install`. Python 3.14 via the `py` launcher; venv in `.venv/`.
- Do not move to the next stage until Sam says so.
- Within each stage, go step by step: present the information, the options, pros and cons
  and a recommendation for one step, then stop for Sam's choice. Never write several steps
  in one go.
- Sam makes all commits himself. At the end of every finished step, give a copy-paste block:
  `git add .`, `git commit -m "<message>"`, `git push`. Never commit or push.
- Setup instructions must list every prerequisite with full numbered steps.
- METHANE_PLUME_PROJECT_PLAN.md is gitignored (private job-application context); keep it out of the repo.
- DECISIONS.md (gitignored, local) is Sam's learning record: after every decision, add an entry
  (question, options, chosen, why, evidence, learning point). Keep it in step with this file.
- Keep it solid and simple: add a step, term or flag only if it fixes a real, measured problem;
  Sam must be able to explain every part. A solid beginner's attempt, not expert-level.
- Sam wants the whole project in one conversation (context compression preferred over a
  fresh session). Keep CLAUDE.md and DECISIONS.md current so compression loses nothing.

## Stages

0. Setup and site facts
1. TROPOMI screening
2. Sentinel-2 scene selection
3. MBMP retrieval
4. Plume masking
5. Emission rate (IME)
6. Validation and short time series
7. README

## Progress

### Stage 0 - Setup and site facts (in progress, started 11 Dec 2026)
- Done: .gitignore, CLAUDE.md, repo skeleton, requirements.txt.
- Done: .venv (Python 3.14.2); all requirements installed (ee 1.7.56, rasterio 1.5.2 /
  GDAL 3.12.2 with native COG driver, geopandas 1.2.1).
- Done: paper facts extracted (HTML version; supplement returned 404). Pending Sam's
  confirmation before writing to config.yaml. Paper retrieval domain: 4 x 4 km centred
  on source (Sect. 3.4, 4.2).
- Done: GEE working. Project ID famous-axon-517414-p3 (display name Methane-Plume-Monitoring),
  Earth Engine API enabled, registered non-commercial. Test query OK: 288 S2_HARMONIZED
  granules over the source Oct 2019-Sep 2020 (vs 121 passes in paper; overlapping
  tiles/orbits to dedupe in Stage 2).
- Done: git init (branch main), remote origin = https://github.com/samw0907/MethanePlumeMonitoring.git
  (remote empty). Plan file gitignored.
- Confirmed by Sam: paper values (store both max rates, 51.9 abstract / 59.1 text) and
  AOI option A (4 x 4 km centred on source).
- Done (step 0.3): config.yaml sections gee, site, aoi written. Verified in GEE: source is
  covered by tiles 31SGR (EPSG:32631) and 32SKA (EPSG:32632), 144 granules each Oct 2019-Sep 2020;
  the 4 x 4 km box is fully inside both (40,000 valid B12 px on 20 Nov 2019).
- Done (step 0.4): config.yaml dates section (option C: wide search window + active window +
  main/check reference dates). Verified in GEE: all 4 reference dates exist on 32SKA with the
  paper's spacecraft; 32SKA has exactly 121 granules 2019-10-09..2020-08-09 (= paper's 121 passes).
  2019-10-06 tile cloud 7.2%: check AOI cloud in Stage 2.
- Done (step 0.5): config.yaml `published_estimates:` section (comparison targets only;
  method constants added at their own stages). Framing agreed and recorded above; plan
  file updated with framing and the known future decision points.
- Stage 0 complete (11 Dec 2026).

### Stage 1 - TROPOMI screening (in progress, started 11 Dec 2026)
- Checked in GEE: COPERNICUS/S5P/OFFL/L3_CH4, 2018-11-28 to 2026-12-07. Bands include
  CH4_column_volume_mixing_ratio_dry_air (+ _bias_corrected, _uncertainty), aerosol and angle
  bands. Grid 0.01 deg (~1.1 km) in EPSG:4326, oversampling ~5.5 x 7 km native pixels.
  88 of ~300 days in the active period have a valid value at the source pixel.
- Steps: 1.1 regional AOI, 1.2 band/QA, 1.3 time window, 1.4 anomaly definition, 1.5 script + map.
- Done (step 1.1): regional AOI 3 x 3 deg centred on site (config `tropomi:`).
- Done (step 1.2): bias-corrected band primary, uncorrected as check; no extra QA. Evidence
  (3 deg box, active period, per-pixel means): uncorrected median 1895.4 ppb, SD 4.2;
  bias-corrected median 1883.4 ppb, SD 5.6; correction itself varies spatially (SD 4.6 ppb,
  p5-p95 -18.8 to -4.4). Valid days per pixel p5/p50/p95 = 73/93/112. GEE catalog: L3 built
  with validity > 50; "qa_value < 0.5 does not remove all bad pixels"; flight-direction stripes;
  multiply provided uncertainty by 2.
- Done (step 1.3): option C. Screening map = event-period mean (2019-10-09..2020-08-09); extra
  panel = event minus season-matched after period (2020-10-09..2021-08-09) to remove persistent
  artefacts. Figure plan: corrected anomaly, uncorrected anomaly, event-minus-after difference.
- Done (step 1.4): option C. Maps = ppb minus regional median (median, not mean, so the field
  doesn't bias it). Source summary table adds percentile rank and robust z = anomaly /
  (1.4826 MAD). Per-pixel temporal z-score rejected (correlated errors overstate significance).
- Done (step 1.5): source area = 0.1 deg box (option B). utils.py (config, ee init, snapped S2
  AOI) and src/01_tropomi_screen.py written and run (45 s). Outputs: outputs/figures/
  01_tropomi_screen.png, outputs/tables/01_tropomi_summary.csv, data/tropomi/tropomi_means.tif.
  Source-area results (anomaly ppb / percentile / robust z): (a) corrected -1.3 / 38 / -0.28;
  (b) uncorrected +0.6 / 55 / 0.12; (c) event minus after +4.7 / 86 / 1.53.
  Diff regional median -11.3 ppb (after period higher; consistent with global CH4 growth).
  Maps dominated by persistent +/-15 ppb features in both bands; low blobs likely at towns/
  sebkhas (Ouargla, Touggourt, Hassi Messaoud town) - hypothesis, not yet checked.
  No "stands out" threshold was fixed before results; conclusion holds under z>=2 or 95th pct.
- Stage 1 reviewed (11 Dec 2026). Sam: continue as planned; revisit framing at the end (see
  open questions).

## Decisions log

| Date | Stage | Decision | Choice | Reason |
|---|---|---|---|---|
| 11 Dec 2026 | 0 | Repo root | This folder (MethanePlumeDetection), not a nested methane-plume-s2/ | Simpler |
| 11 Dec 2026 | 0 | S2 AOI size | A: 4 x 4 km centred on source, size kept in config | Matches paper; percentile mask, c fit and precision comparable |
| 11 Dec 2026 | 0 | config.yaml layout | One file grouped by topic, separate `paper:` section | Single file, published facts kept apart from our choices |
| 11 Dec 2026 | 0 | AOI geometry | Square in UTM, snapped to 20 m S2 grid | No resampling; exact pixel areas for IME |
| 11 Dec 2026 | 0 | S2 tile / CRS | 32SKA, EPSG:32632 (filter MGRS_TILE) | Paper's tile; each pass is duplicated in 31SGR, so filter to avoid double counting |
| 11 Dec 2026 | 0 | Date windows | Search 2019-09-01..2020-09-30; active 2019-10-09..2020-08-09 | Exact paper comparison plus plume-free controls for false-positive check |
| 11 Dec 2026 | 0 | Paper values in config | Comparison results now (`published_estimates:`); method constants at their stages | Each constant introduced with its explanation |
| 11 Dec 2026 | 0 | Project framing | Standalone analysis; paper = method source + independent comparison | Portfolio should present own analysis, not a copy |
| 11 Dec 2026 | 1 | TROPOMI regional AOI | 3 x 3 deg (~300 km) centred on site | Clean desert background without large-scale gradients; 10 deg context map optional at step 1.5 |
| 11 Dec 2026 | 1 | TROPOMI band | Bias-corrected primary, uncorrected check; GEE QA only | Albedo correction changes spatial pattern by ~5 ppb; showing both tests robustness |
| 11 Dec 2026 | 1 | TROPOMI time window | Event mean + event minus season-matched after period | Screen plus a test against persistent albedo artefacts (MBMP logic at TROPOMI scale) |
| 11 Dec 2026 | 1 | TROPOMI anomaly | ppb above regional median on maps; percentile + robust z for source | Physical, comparable maps plus an objective "stands out" number |
| 11 Dec 2026 | 2 | Cloud mask | Cloud Score+ | Detects thin cloud, haze and shadow, the failures that mimic or hide plumes |
| 11 Dec 2026 | 2 | Clear-sky rule | cs_cdf >= 0.6, >= 99% of AOI clear | Natural break in data; excludes 3 hazy dates; no cloud masking needed in Stage 3 |
| 11 Dec 2026 | 2 | Reference dates | One fixed pre-event ref per satellite + orbit (4) | Matches viewing direction; simple, plume-free; paper's pair kept for comparison |
| 11 Dec 2026 | 3 | Forward model | Own layered Beer-Lambert LUT; paper linear sensitivity as cross-check | Same physics as paper, validatable against its published sensitivities |
| 11 Dec 2026 | 3 | Forward model settings | HITRAN2020, fixed H2O, 50 layers, flat solar, SRF v4.0, 172 m | Match paper; deviations cheap or shown minor |
| 11 Dec 2026 | 3 | Forward model validation | Accept (within ~6-10% on whole-profile test); plume layer for retrieval | Structure matches; residual << rate uncertainty; no fudge factor |
| 11 Dec 2026 | 3 | c fit | Zero-intercept OLS per date, excluding 1 km around source | Paper's form; intercept fit raises MBMP noise 0.0093 -> 0.0133; plume can't bias c |
| 11 Dec 2026 | 3 | Inversion | Lookup table per date (-2..20 mol/m2, 0.01 step) | Same answer as Gauss-Newton for monotonic 1-D model, ~100x faster |
| 12 Dec 2026 | 4 | Mask threshold | Scene 95th percentile + 3x3 median (paper) | Keeps U_eff calibration valid; artefacts handled spatially in 4.2 |
| 12 Dec 2026 | 4 | Mask spatial rule | Grow from source, gaps <= 200 m | Paper's literal rule gives ~2 t false IME on controls; keeps detached puffs |
| 12 Dec 2026 | 4 | Detection rule | Detected IME > 200 kg; possible 100-200 kg | 0/24 control false alarms at 200; honest about the conservative cost |
| 12 Dec 2026 | 4 | Background offset | Subtract scene median (>1 km, outside mask); detection line stays 200 kg | Zero background as in calibration; no threshold tuning to one control |
| 12 Dec 2026 | 4 | Scene-quality flag | Artefact share > 0.25 flagged (out of rate stats); 0.15-0.25 check | Objective; removes 2020-06-27 haze (5,993 kg, 5.3 m/s wind) |
| 12 Dec 2026 | 4 | Wind-direction check | Not adopted (A); considered and recorded | Weather data less precise than the plume itself; filter would drop real calm-day plumes |
| 12 Dec 2026 | 4 | Edge clipping | B: masks grow over 8 x 8 km; c, threshold, background on central 4 km | 5 largest real plumes were cut off; reach up to 4.5 km |
| 12 Dec 2026 | 5 | Wind source | GEOS-FP primary, ERA5 second product | Paper's source keeps Stage 6 comparison clean; spread shows wind sensitivity |
| 17 Dec 2026 | 5 | U_eff | Paper LES relation 0.33 U10 + 0.45 | Only calibration for S2 + this mask |
| 17 Dec 2026 | 5 | Length scale L | sqrt(mask area) | Calibrated together with U_eff |
| 17 Dec 2026 | 5 | Uncertainty | Quadrature: wind 50%, U_eff 15%, mask-shift IME noise, post-fire reference term | Paper structure, cited conventions, simple |
| 17 Dec 2026 | all | Keep it simple | Only add steps that fix a measured problem | Sam must explain every part; solid beginner attempt |
| 17 Dec 2026 | 6 | Paper comparison | Summary numbers only | Uses only what the paper states; simple |
| 17 Dec 2026 | 6 | Event total | Mean detected x duration (main) + non-detections as zero (lower limit) | Persistence assumption made visible |
| 17 Dec 2026 | 7 | README structure | One moderate README; TROPOMI as supporting regional screen | Simple, explainable |
| 11 Dec 2026 | 0 | Plan file | Gitignored | Contains private application context |

## Open questions carried forward

- (Resolved 5.1) Wind: GEOS-FP primary, ERA5 second product.
- Paper's RT model (100-layer, HITRAN2016) is not public. How to build m(dOmega) is a Stage 3 decision.
- Per-date Algerian rates appear only in Fig. 6 (no table, supplement 404). Validation
  targets need a decision at Stage 6.
- Paper's max Algerian rate: 51.9 t/h (abstract) vs 59.1 t/h (Sect. 4.2, 5).
- REVISIT AT END (Stage 7): TROPOMI screen did not flag the source (9 t/h is below TROPOMI's
  practical single-source limit here). Option A, kept for later: keep Stage 1 but rebalance the
  README so TROPOMI is supporting context ("limits for single sources") and Sentinel-2 carries the
  headline. Other options considered: B drop TROPOMI; C add Korpezhe (one-minute TROPOMI test
  offered, not run). Sam wants it mentioned in the README either way.

### Stage 2 - Sentinel-2 scene selection (in progress, started 11 Dec 2026)
- 157 S2_HARMONIZED images on 32SKA in search window. Mean B11 ~0.60, B12 ~0.52 (20 Nov 2019).
- Steps: 2.1 cloud method, 2.2 clear threshold, 2.3 reference dates, 2.4 script + scene table.
- Done (step 2.1): Cloud Score+ (GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED). Handles thin cloud,
  haze and shadow; check bright-sand false flags in 2.2.
- Done (step 2.2): option A, cs_cdf >= 0.6 per pixel, >= 99% of AOI clear. Evidence: on 90
  tile-clear dates AOI clear >= 99.4% (no bright-sand false flags). Event-period dates: 107 at
  >=99%, 3 at 95-99% (9 Jan, 24 Jan, 13 Apr 2020: scene-wide mean cs 0.74-0.80 vs ~0.89 clear,
  i.e. haze), 0 at 90-95%, 11 below. Paper: 109 cloud-free.
- Done (step 2.3): option B, references per satellite + relative orbit. Tile seen from orbit 22
  (10:22, VAA ~105, VZA 7.4) and orbit 65 (10:32, VAA ~286, VZA 9.4). Paper's refs mix orbits.
  Ours: S2A_22 2019-10-01, S2A_65 2019-10-04, S2B_22 2019-10-06, S2B_65 2019-09-29. Plume-free
  pool = 28 clear dates (11 pre, 17 post). Post-event set for Stage 6 robustness (rule TBD).
  Stage 3 can measure orbit-matched vs mismatched noise. SZA mismatch unavoidable (pool ~25-40
  deg; event ~10-57 deg).
- Done (step 2.4): src/02_s2_scene_select.py (+ utils s2_aoi_ee, s2_collection). Outputs:
  outputs/tables/02_scene_table.csv (one row per image, incl. system_index for Stage 3),
  outputs/figures/02_scene_timeline.png. Results: 157 images; event 107 clear / 14 cloudy;
  controls 7 pre + 17 post clear; 4 refs all 100% clear, baseline 05.00. Clear event targets
  per group: S2A_22 26, S2A_65 28, S2B_22 24, S2B_65 29. d_sza vs ref -22 to +21 deg;
  baseline matches ref for 53% of clear event targets. Two S2B orbit 22 passes (~2019-11-25,
  ~2020-02-03) missing from the GEE archive on both tiles (not a filter issue).
- Stage 2 complete (11 Dec 2026).

### Stage 3 - MBMP retrieval (in progress, started 11 Dec 2026)
- Steps: 3.1 forward model approach, 3.2 model inputs + validation vs paper sensitivities,
  3.3 c fit, 3.4 inversion + multi-pass + units, 3.5 test on 2019-11-20 then all dates (COGs).
- Done (step 3.1): own layered Beer-Lambert forward model (option A); paper's linear
  sensitivity (B) kept as cross-check. Validation target: MBSP -0.029 (S2A), -0.022 (S2B);
  SBMP -0.035 / -0.027; doubled column, SZA 40, VZA 0, sea level.
- Step 3.2 (in progress): settings approved as recommended (HITRAN2020, fixed US Std H2O
  14.2 kg/m2, 50 layers checked vs 100, flat solar). Config `forward_model:`. Downloads done:
  hitran-api 1.3.0.0 + openpyxl in .venv (add to requirements); HITRAN lines 22 MB in
  data/hitran (no account needed); ESA SRF v4.0 xlsx in data/srf (+ srf_b11_b12.csv extract;
  v5.0 exists but applies from baseline 05.13). SRF ranges: S2A B11 1551-1676, B12 2079-2320;
  S2B B11 1547-1675, B12 2067-2302 nm (S2B B12 ~17 nm shorter -> weaker CH4 sensitivity).
  Site elevation 172 m (SRTM). src/forward_model.py written (cross sections cached in
  data/forward_model/sigma_z{elev}_L{n}.npz, 12 workers). Uniform 1875 ppb gives 0.669 mol/m2
  at sea level (paper 0.65; paper likely used a stratosphere-decreasing profile); validation
  doubles with dOmega = 0.65.
- Done (step 3.2): validation run (src/forward_model.py main; ~15 min first build, cached
  after). Plume-layer +0.65: ours ~30% more sensitive than paper in all 4 cases, same ratios.
  Whole-profile doubling (paper-comparable): S2A MBSP -0.0316 vs -0.029 (-8.9%), S2B MBSP
  -0.0242 vs -0.022 (-10.2%), S2A SBMP -0.0372 vs -0.035 (-6.2%), S2B SBMP -0.0294 vs -0.027
  (-8.7%). 50 = 100 layers. Decision A: accept; retrieval uses plume layer; ~8% residual stated
  (rates ~8% low vs paper's model); revisit real solar spectrum in Stage 6 if rates run low.
  Committed by Sam.
- Done (step 3.3): c = zero-intercept OLS of c*R12 ~ R11 per date, excluding pixels within
  1 km of source (config `retrieval:`). Test 2019-11-20 vs 2019-10-01: MBMP dR noise 0.0093 for
  all proportional fits (~0.15-0.2 mol/m2, paper 0.18); intercept fit worse (0.0133). No
  saturated flare pixels. utils.fetch_s2_bands added (computePixels on snapped grid). Test
  arrays cached in data/test_20191120.npz.
- Step 3.5 part 1 done: src/03_mbmp_retrieval.py --date 2019-11-20. Plume clearly visible, from
  source ~1 km north, fainter extension towards the north edge (possible clipping at 2 km: revisit
  AOI in Stage 4). MBMP precision: SD 0.138 / robust 0.105 mol/m2 (orbit-matched ref
  2019-10-01), SD 0.124 / robust 0.090 (paper ref 2019-10-04, orbit 65). Paper's MBMP precision
  for this date 0.13 mol/m2. Orbit matching NOT better on this date; verdict needs all dates.
  Residual negative band along south edge (dunes, shadows; SZA diff +15 deg) and a pipeline/road
  line at bottom left. Offset +0.017 mol/m2. Outputs: outputs/figures/03_mbmp_2019-11-20.png,
  outputs/rasters/mbmp_2019-11-20.tif (COG).
- Step 3.5 part 2 done: `--all` ran 131 clear targets (3.5 min). Outputs: outputs/rasters/
  mbmp_<date>.tif (orbit-matched, main), outputs/rasters/paper_ref/ (paper refs),
  outputs/tables/03_retrieval_summary.csv. Median noise event: SD 0.150, robust 0.112 mol/m2
  (paper site mean 0.18). Orbit-matched vs paper refs (67 dates where they differ): lower SD on
  58/67, median ratio 0.93, Wilcoxon p=3e-9 -> orbit matching kept, now evidence-based. Noise vs
  |dSZA| rho 0.20 (p 0.04); baseline match 0.141 vs mismatch 0.161; monthly medians 0.13-0.17.
  S2B_65 noisier (0.176) than S2A_22 (0.122), as expected from S2B's weaker B12 sensitivity.
  Mean dOmega within 500 m: event median +0.037, controls -0.012. Max outside LUT 0.07%.
  Check in Stage 4: dates with SD >> robust SD (2019-10-29 SD 0.54 vs 0.13; 2019-11-08;
  2019-10-16; 2020-09-03; 2020-09-25).
- Stage 3 complete (12 Dec 2026).

### Stage 4 - Plume masking (in progress, started 12 Dec 2026)
- Steps: 4.1 threshold, 4.2 spatial rule / clean-up, 4.3 detection rule, 4.4 background offset,
  4.5 script + figures + checks (flagged dates, north-edge clipping).
- Evidence (outputs/figures/04_mask_options.png): paper's rule alone gives IME 1,906 kg on control
  2020-08-29 (plume date 2019-11-20: 2,423 kg); 2019-10-29 SW-corner blob (likely missed haze)
  gives 18,800 kg. 2019-11-20 plume has a detached puff 1.3-2 km north (source-touching rule
  loses it).
- Done (step 4.1): threshold = scene 95th percentile + 3x3 median filter (paper; keeps U_eff
  calibration valid). Config `masking:`.
- Done (step 4.2): grow from source (seed: pieces within 200 m), bridging gaps <= 200 m. Test on
  all dates (outputs/tables/04_mask_rule_test.csv): no spatial rule -> controls median IME
  2,004 kg; gap 200 m -> controls median 0, p90 97, max 199 kg; events median 304, p90 769;
  2019-11-20 2,107 kg (keeps detached puff); 2019-10-29 haze blob dropped (180 kg real plume).
- Done (step 4.3): two tiers. Detected IME > 200 kg (69% of events, 0/24 controls); possible
  100-200 kg (84% cumulative, 2/24 controls). Rates for both, reported separately. Thresholds
  were set on uncorrected IME; re-check after the 4.4 background decision.
- Done (step 4.4): subtract scene background (median dOmega >1 km from source, outside mask)
  before IME. Scene offsets median +0.001, 5-95% -0.011..+0.023 mol/m2; local-ring correction
  rejected (+0.021, plume edge). After correction: detected (>200 kg) 73/107 events, 1/24
  controls (201 kg) -> line kept at 200, false-alarm rate reported as 1/24.
  outputs/tables/04_background_test.csv.
- Done (step 4.5): src/04_plume_mask.py -> outputs/tables/04_plume_masks.csv, masks in
  outputs/rasters/masks/, outputs/figures/04_mask_gallery.png. Detected 73/107 events, 1/24
  controls; possible 17 / 2. Detected median IME 457 kg, median L 272 m; 5/73 touch AOI edge
  (incl. 3 of the 4 largest real plumes: 2019-12-05, 2020-02-11, 2020-02-28).
- Done (step 4.6): scene-quality flag B (config `masking.quality`). Flagged (excluded from rate
  stats): 2019-10-16, 2019-11-08, 2020-06-27 (only detection, 5,993 kg haze), 2020-08-24,
  2020-09-03, 2020-09-25. Check: 2019-12-28, 2020-01-07, 2020-08-29, 2020-08-31.
  ERA5 10 m wind quick check (not yet the Stage 5 choice): 2020-06-27 5.3 m/s (not calm);
  largest real plumes on calmest days. Plume direction (mass-weighted centroid) vs ERA5 wind
  on 72 detected, non-flagged dates: median diff 19 deg, 71% within 45, 8% over 90 (light
  winds < 2 m/s worse). Random would give median 90, 25% within 45.
- Done (step 4.7): wind-direction check considered, not adopted (A); see DECISIONS.md 4.7.
- Done (step 4.8): edge clipping fixed with option B at 8 x 8 km (config aoi.mask_size_m).
  `03_mbmp_retrieval.py --wide` -> outputs/rasters/wide/ (3 min; central 4 km identical to 4 km
  rasters, max diff 2e-7). 04 now reads wide rasters: c, threshold, background, artefact share on
  central 4 km; growth over 8 km. Masks (outputs/rasters/masks/) now on the 8 km grid. Only the
  5 clipped dates change (IME 11-20 3,537; 11-30 6,577; 12-05 6,869; 02-11 3,488; 02-28 5,454 kg);
  max reach 4.5 km, none touch 8 km edge. Table adds ime_inside_4km_kg, leaves_4km_box.
  Caveat: 2019-11-30 far part (2-3.5 km NW) patchy, less clearly plume.
- Done (step 4.9): background for outer mask parts A (single central background; +/-10% on
  the 5 extended dates, shown in Stage 6).
- Stage 4 complete (12 Dec 2026).

### Stage 5 - Emission rate (in progress, started 12 Dec 2026)
- Steps: 5.1 wind source, 5.2 U_eff relation, 5.3 L and rate formula, 5.4 uncertainty,
  5.5 script + rate table + figure.
- Wind at pass (GEE, m/s): 2019-11-20 ERA5 0.48, ERA5-Land 0.44, MERRA-2 1.02, GEOS-CF 1.56;
  2019-12-05 0.18 / 0.09 / 1.90 / 2.17; 2020-06-27 5.29 / 5.63 / 4.00 / 3.96. Products agree in
  moderate wind, differ up to 10x in calm. GEOS-CF htf U/V level not confirmed.
- Done (step 5.1): wind B, GEOS-FP primary (NASA OPeNDAP, config `wind:`), ERA5 second.
  src/05_wind.py -> outputs/tables/05_wind.csv; GEOS-FP responses cached in data/wind/.
  Event dates: GEOS-FP median 4.16, ERA5 4.26 m/s; r 0.84; ratio 10-90% 0.62-1.60; direction
  diff median 24 / 16 / 9 deg for <2 / 2-4 / >4 m/s. Worst: 2019-12-05 GEOS-FP 3.43 vs ERA5 0.47.
- Done (step 5.2): U_eff = 0.33 U10 + 0.45 (paper, A).
- Done (step 5.3): L = sqrt(mask area) (A). Preview median 9.4 t/h GEOS-FP, 9.0 ERA5.
- Done (step 5.4): A, simplified (DECISIONS 5.4, P4). Wind 50% on U10, U_eff 15%, mask-shift IME
  noise, reference term 41% (post-fire refs). Median total 61%; median rate 9.4 t/h (ERA5 9.0).
  Rates for detected only. Controls 17 (7 flare dates excluded, grp "flare"): 1/17 false alarms.
  Quality labels ok/flagged only. Flare window in config dates.flare_start/end.
- (Earlier 5.4 notes:) Sam chose A (quadrature: wind, mask-shift IME noise, reference-set
  term). src/05_rates.py -> outputs/tables/05_rates.csv; config `rate:`. 03 `--wide --ref-set post`
  -> outputs/rasters/wide_postref/; 04 process(cfg, folder, save) reusable. Results so far (72
  detected non-flagged): median 9.4 t/h GEOS-FP, 9.0 ERA5; wind term median 23% (U10 error 33%
  per product = ln-ratio SD 0.46/sqrt2); IME noise median 22% (8 km placements, rotations).
- KEY FINDING: FIRE/FLARE AT SOURCE 2020-08-11..2020-08-26 (every clear pass): source/ring
  reflectance B12 ~2.2, B11 ~1.9, B8 ~1.2 (hot-source signature); normal before (<=08-09) and from
  08-29 (08-29 darker 0.93, possible burn scar). Post refs in config `dates.reference.post`
  (08-11..08-19) all fall in the fire -> ref-set term 148% INVALID. Also 7 of 24 control dates are
  fire dates -> false-alarm test should use 17 clean controls (1/17, the 2020-09-15 201 kg).
  Resolved: post-fire refs 09-15/09-18/09-20/09-13 (config dates.reference.post).
- Research done (deep research, 4 passes): reports/Satellite methane quantification standards.md,
  notes in research_notes/ (both gitignored). Key: NIST IR 8575 (2025) common practices; U_eff
  model error 10-20% random + 0-9% systematic (Gorrono 2023); wind error convention ~50%; low wind
  < 2 m/s flag; MARS uses ERA5-Land onshore; detection threshold wording; blind tests show
  uncertainties too small. Adopted/not adopted: DECISIONS P4 (keep it simple).
- Done (step 5.5): outputs/figures/05_rates_timeseries.png (05_rates.py): 72 event rates +/- 1 sigma
  (GEOS-FP), ERA5 as orange dashes, flagged 2020-06-27 as x, control false alarm 2020-09-15 as
  diamond (would read 6.7 t/h), flare span, no-detection ticks. Note for README: 200 kg IME is a
  ~3-8 t/h rate threshold depending on L and wind (smallest detected rate 2.8 t/h).
- Stage 5 reviewed (17 Dec 2026). Caveats: mask differs from U_eff calibration (stated, not
  tested); forward model ~8% more sensitive (rates ~8% low); detection line ~3-8 t/h vs 1.1-2.4
  t/h published; 2020-09-15 ref may hold a small plume; 50%/15% are cited conventions.
  Stage 6 plan (simple): compare with paper (mean 9.3 t/h, 98 rated passes), event total with
  stated assumptions, short note on 2024 MARS alerts (no same-source claim).
- Stage 5 complete (17 Dec 2026). Next: Stage 6 when Sam says so.

### Stage 6 - Validation and time series (in progress, started 17 Dec 2026)
- Steps: 6.1 what to compare, 6.2 event total, 6.3 script + table + figure.
- Done (step 6.1): A, summary-level comparison with the paper only (no Fig. 6 digitising).
- Done (step 6.2): C. Main total = mean detected rate x 306 d = 74 +/- 5 Gg (paper 66); lower limit
  with non-detections as zero = 51 Gg.
- Done (step 6.3): src/06_validation.py -> outputs/tables/06_comparison.csv,
  outputs/figures/06_rate_comparison.png. Mean 10.1 +/- 5.9 vs paper 9.3 +/- 5.5 t/h (0.9 combined
  SE); 2nd refs 10.3 vs 10.0; 2019-11-20 10.5 +/- 7.4 vs 8.5 +/- 5.7; range 2.8-49.4 vs 2.6-51.9;
  detections 73/107 vs 101/109; total 74 +/- 5 Gg vs 66, lower limit 51 Gg; false alarms 1/17.
- Stage 6 reviewed (17 Dec 2026). Conclusion: rates and total agree with Varon 2021 within
  uncertainty; fewer detections by design (conservative line, measured false alarms). README
  caveats: forward model ~8%; mask differs from U_eff calibration; detection line ~3-8 t/h; paper
  duration for 66 Gg not stated; MARS 2024 Hassi Messaoud facility not confirmed same source.
- Stage 6 complete (17 Dec 2026). Stage 7 inputs: TROPOMI
  framing (option A, supporting context), README wording from DECISIONS P4, figures to docs/figures,
  setup instructions with every prerequisite; town/sebkha TROPOMI hypothesis likely dropped (P4).

### Stage 7 - README (in progress, started 17 Dec 2026)
- Steps: 7.1 structure, 7.2 housekeeping (figures to docs/figures, empty placeholder scripts,
  requirements), 7.3 README text, 7.4 setup instructions + final check.
- Done (step 7.1): A, one moderate README; TROPOMI as short regional-screen section (option A).
- Done (step 7.2): removed empty src/00_site_setup.py, 05_ime_rate.py, 06_validate.py; 5 figures
  copied to docs/figures (256-colour PNG, 3.0 MB); requirements -geopandas +pyproj.
- Done (step 7.3): README in plain academic register (Sam rejected first draft as article-style).
- Done (step 7.4): src/00_get_data.py (HITRAN + ESA SRF v4.0, verified identical to analysis inputs);
  README Setup with 8 numbered steps incl. Earth Engine project. Next: Stage 7 review / final check.
- Step 3.4 done: lookup-table inversion chosen (A). src/mbmp.py written (source_distance,
  fit_c, delta_r, lookup_table, invert, retrieve_pass, mol_m2_to_ppb). Check vs Gauss-Newton on
  300 px of 2019-11-20: max diff 7.5e-6 mol/m2; LUT 1 s/date vs GN ~4.5 min/date. No pixels
  outside LUT. Single-pass SD 0.30 mol/m2. Sam on departures from the paper: tweaks welcome if they reduce
  error risk with solid reasoning; always state the case (paper silent / tool unavailable /
  evidence) and the evidence (DECISIONS.md P3).
- Verified from PDF text (p. 4): Eq. 1 dR_SBMP = (c*R12 - R'12)/R'12; Eq. 3 dR_MBSP =
  (c*R12 - R11)/R11. c by least squares "of R12 against R11 across the scene" (SBMP: zero
  intercept stated; MBSP: intercept not stated). Regression direction and whether plume pixels
  are excluded from the fit are NOT stated -> Step 3.3 decisions.
- Stage 2 check: 32SKA images in search window come from baselines 02.08 (16), 02.09 (71),
  05.00 (70). S2_HARMONIZED removes the 05.00 offset, but prefer same-baseline target/reference
  pairs where possible (Step 2.3).
- Open hypothesis: TROPOMI low blobs at towns/sebkhas (Ouargla, Touggourt, Hassi Messaoud town);
  could check against true colour before README.
