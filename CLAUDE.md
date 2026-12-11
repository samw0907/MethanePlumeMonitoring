<!-- CLAUDE.md -->
# Methane Plume Detection and Rate Estimation | Hassi Messaoud, Algeria

Replication of Varon et al. 2021 (AMT 14, 2771-2785, https://doi.org/10.5194/amt-14-2771-2021):
Sentinel-2 MBMP methane plume detection plus IME emission rate estimation, with a
Sentinel-5P TROPOMI regional screen first. Full plan: METHANE_PLUME_PROJECT_PLAN.md.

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
- Pending: config.yaml, written step by step with Sam.

## Decisions log

| Date | Stage | Decision | Choice | Reason |
|---|---|---|---|---|
| 11 Dec 2026 | 0 | Repo root | This folder (MethanePlumeDetection), not a nested methane-plume-s2/ | Simpler |
| 11 Dec 2026 | 0 | S2 AOI size | A: 4 x 4 km centred on source, size kept in config | Matches paper; percentile mask, c fit and precision comparable |
| 11 Dec 2026 | 0 | Plan file | Gitignored | Contains private application context |

## Open questions carried forward

- Paper uses GEOS-FP 10 m wind; plan says ERA5. Decide at Stage 5.
- Paper's RT model (100-layer, HITRAN2016) is not public. How to build m(dOmega) is a Stage 3 decision.
- Per-date Algerian rates appear only in Fig. 6 (no table, supplement 404). Validation
  targets need a decision at Stage 6.
- Paper's max Algerian rate: 51.9 t/h (abstract) vs 59.1 t/h (Sect. 4.2, 5).
