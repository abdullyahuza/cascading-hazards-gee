# Google Earth Engine (GEE) Comparative Framework Scripts

This directory implements all **6 analytical stages** plus publication map and hotspot exports for the comparative cascading-hazard framework defined in [docs/notes/INTRO.TXT](../docs/notes/INTRO.TXT) and visualized in [fig1_comparative_gee_framework.svg](../figures/fig1_comparative_gee_framework.svg).

All `Export.table.toDrive` and `Export.image.toDrive` tasks write directly into the Google Drive folder **`cascading-hazards`** (`EXPORT_FOLDER = 'cascading-hazards'`), matching the local `cascading-hazards/` directory in this repository.

## File Structure
| Script | Stage | Research Objective | Purpose |
|---|---|---|---|
| `00_config_study_areas.js` | Stage 0 | Shared / RO3 | Study-area definitions (`MYS_HULU_LANGAT_2021`, `BGD_CHA_2017`, `BGD_COXS_BAZAR_2017`), `EXPORT_FOLDER = 'cascading-hazards'`, GEE dataset registry, shared vs. locally calibrated parameter presets. |
| `01_rainfall_analysis.js` | Stage 1 | RO1 | Event total, peak 24 h / 72 h intensity, 7/14/30-day antecedent rain, climatological ratio (CHIRPS Daily + GPM IMERG v07). |
| `02_landslide_susceptibility.js` | Stage 2 | RO1 | Copernicus GLO-30 DEM terrain factors, Sentinel-2 NDVI/NDMI, ESA WorldCover, Tier A slope-gated SPI MCI baseline + Tier B Random Forest with AUC-ROC validation. |
| `03_drainage_connectivity.js` | Stage 3 | RO2 | MERIT Hydro channel network, distance to channel, HAND, Borselli-style Index of Connectivity (IC) proxy, normalized connectivity index ($C_{\text{norm}}$). |
| `04_flood_extent_s1.js` | Stage 4 | RO1 / RO2 | Same-orbit Sentinel-1 IW GRD pre- vs. event $\Delta\sigma^0$ + specular VH ceiling, focal speckle filter, JRC permanent-water & slope masks, Precision/Recall/F1/IoU/Kappa validation. |
| `05_cascading_hazard_zones.js` | Stage 5 | RO2 | Continuous CHPI index, 5-class Potential Cascading-Hazard Zonation (PCHZ), and HydroBASINS sub-catchment hotspot CSV export. |
| `06_transferability_comparison.js` | Stage 6 | RO3 | Runs Malaysia & Bangladesh under both `SHARED_DEFAULT` and `LOCALLY_TUNED` modes and exports `Stage6_Transferability_Comparison_MYS_BGD_v2.csv` to `cascading-hazards/`. |
| `07_export_maps_and_hotspots.js` | Stage 7 | RO2 / Maps | Projection-locked standalone v2 script exporting `Map_PCHZ_RGB_v2_*.tif`, `Map_CHPI_RGB_v2_*.tif`, and `Stage5_SubBasin_Hotspots_v2_*.csv` to `cascading-hazards/`. |
| `run_all_standalone.js` | All (0–6) | Full Pipeline | Zero-`require()` all-in-one standalone script for running `COMPARISON_ALL`, `SINGLE_MYS`, or `SINGLE_BGD` directly in GEE Code Editor. |

## Quickstart in GEE Code Editor
1. **Upload GEE-ready validation assets via `Assets → NEW → Table Upload`** (from `processed/gee_uploads/`):
   - **Bangladesh CHA landslide inventory (730 cleaned WGS84 points):** `bgd_cha_landslides_wgs84_shp.zip` (or `bgd_cha_landslides_wgs84.csv`)
   - **Malaysia flood reference (EOS-RS Dec 2021):** `mys_eos_rs_dec2021_flood_shp.zip`
   - **Bangladesh flood reference (UNOSAT May–Jun 2017):** `bgd_unosat_chittagong_20170530_shp.zip` (and optionally `bgd_unosat_coxsbazar_20170601_shp.zip`)
2. **Run standalone (`run_all_standalone.js` and `07_export_maps_and_hotspots.js`)** by pasting into the GEE Code Editor, updating `USER_ASSETS` to your asset IDs, and running the queued Tasks — all CSVs and GeoTIFFs export cleanly to your Google Drive folder **`cascading-hazards/`**.
3. **Sync exported files locally** by copying the downloaded `cascading-hazards/` contents into `./cascading-hazards/` in this repository, then re-run `scripts/generate_figures.py`, `scripts/render_spatial_maps.py`, and `scripts/build_manuscript_docx.py`.
