# cascading-hazards-gee

**Rainfall-Induced Landslides and Cascading Floods in Malaysia and Bangladesh: A Comparative Google Earth Engine-Based Framework**

An open-data, six-stage comparative geospatial pipeline in **Google Earth Engine (GEE)** and **zero-dependency Python** for assessing rainfall conditioning, two-tier landslide susceptibility, hillslope-to-channel drainage connectivity, same-orbit Sentinel-1 flood extent, Potential Cascading-Hazard Zonation (PCHZ), and cross-regional workflow transferability across two contrasting monsoon basins:

- **Malaysia:** Hulu Langat and Langat River Basin, Selangor (`3,709.3 km²`, HydroBASINS Level 10) — *December 2021 Tropical Depression 29W*
- **Bangladesh:** Chattogram–Rangamati–Bandarban Chittagong Hilly Areas (CHA) corridor (`21,914.1 km²`, HydroBASINS Level 9) — *June 2017 Extreme Monsoon Event*

---

## Repository Structure

```text
cascading-hazards-gee/
├── gee/                    # Modular (Stages 0–7) and standalone GEE JavaScript scripts
│                           # All Drive exports write to Google Drive folder: cascading-hazards/
├── scripts/                # Zero-external-dependency Python scripts (data audit, figures, maps, .docx)
├── cascading-hazards/      # Exported GEE results (CSV tables + v2 PCHZ/CHPI GeoTIFFs + archive_v1/)
├── data/                   # Open reference archives (CHA, EOS-RS, UNOSAT, GLIDE) & datasource catalog
├── processed/              # Audited WGS84 inventories, screening JSON, audit report & GEE upload bundles
└── figures/                # Publication figures (Figs 1–6 in SVG/PNG) & individual standalone panels
```

---

## Key Empirical Findings (v2 Calibrated Pipeline)

| Metric | Malaysia (Hulu Langat, Dec 2021) | Bangladesh (CHA Corridor, Jun 2017) |
|---|---|---|
| Catchment Domain | 3,709.3 km² (21 HyBAS L10) | 21,914.1 km² (72 HyBAS L9) |
| Rainfall Regime (CHIRPS / IMERG / 14d Ant.) | 209.1 / 296.4 / 138.4 mm (convective burst) | 292.7 / 334.1 / 453.4 mm (double-peak pre-conditioned) |
| Susceptibility AUC-ROC (Tier A MCI vs. Tier B RF) | 0.426 (MCI) vs. **0.856** (RF, n = 57) | 0.685 (MCI) vs. **0.854–0.893** (RF, n = 631) |
| Sentinel-1 Dual-VH Flood Extent & F1 | 2.52–4.09 km² (F1 ≤ 0.002 vs. InSAR EOS-RS) | 431.0–455.3 km² (Prec. 0.292, F1 0.196 vs. UNOSAT) |
| Tuned High-Hazard Landslide Capture (Enrichment) | **43.9%** in 8.16% area (**5.4×**) | **69.6%** in 13.49% area (**5.2×**) |
| Coupled Cascading Zones C3+C4 (Top-5 Sub-Basin Share) | 48.6 km² (**73.8%** in top 5 L10 basins) | 527.8 km² at 30 m (**31.0%** in top 5 L9 basins at 60 m) |

---

## Reproducing the Workflow

### 1. Local Data Audit & GEE Upload Preparation
```bash
python3 scripts/prepare_local_data.py
```
Audits the raw archives in `data/`, corrects 14 misdated June 2017 CHA records (`13/06/207` → `2017-06-13`), reprojects UTM Zone 46N to WGS84, screens candidate catchments, and writes GEE-ready upload bundles to `processed/gee_uploads/`.

### 2. Google Earth Engine Processing
See [gee/README.md](gee/README.md) for asset upload details. All GEE scripts export CSV tables and RGB GeoTIFFs directly to Google Drive folder **`cascading-hazards/`**:
- **`gee/run_all_standalone.js`**: All-in-one Stages 0–6 comparative transferability pipeline (`Stage6_Transferability_Comparison_MYS_BGD_v2.csv`).
- **`gee/07_export_maps_and_hotspots.js`**: Projection-locked v2 PCHZ & CHPI GeoTIFF maps (`Map_PCHZ_RGB_v2_*.tif`, `Map_CHPI_RGB_v2_*.tif`) and HydroBASINS hotspot tables (`Stage5_SubBasin_Hotspots_v2_*.csv`).
- **`gee/00_config_study_areas.js` – `gee/06_transferability_comparison.js`**: Modular per-stage scripts sharing `EXPORT_FOLDER = 'cascading-hazards'`.

### 3. Publication Figures & Framed Spatial Maps
Download the `cascading-hazards/` folder from Google Drive into `./cascading-hazards/`, then run:
```bash
python3 scripts/generate_figures.py       # Figs 1–5 (SVG + 220-DPI PNG + standalone panels)
python3 scripts/render_spatial_maps.py    # Fig 6 framed spatial PCHZ & CHPI maps + standalone panels
```
All Python scripts rely strictly on the Python 3 standard library plus system `gs` (Ghostscript) and `libtiff.so.6` for BigTIFF decoding (no external Python packages required). An optional local manuscript compiler (`scripts/build_manuscript_docx.py`) is also included for building formatted `.docx` output from a local Markdown manuscript draft (`docs/` is gitignored).

---

## Open Earth-Observation & Reference Data Sources

- **Native GEE Datasets:** CHIRPS Daily v2.0 (`UCSB-CHG/CHIRPS/DAILY`), GPM IMERG v07 (`NASA/GPM_L3/IMERG_V07`), Copernicus DEM GLO-30 (`COPERNICUS/DEM/GLO30`), MERIT Hydro v1.0.1 (`MERIT/Hydro/v1_0_1`), WWF HydroBASINS (`hybas_9`, `hybas_10`), Sentinel-1 GRD (`COPERNICUS/S1_GRD`), Sentinel-2 SR Harmonized (`COPERNICUS/S2_SR_HARMONIZED`), ESA WorldCover v200 (`ESA/WorldCover/v200`), JRC Global Surface Water v1.4 (`JRC/GSW1_4/GlobalSurfaceWater`), and NASA Global Landslide Catalog.
- **Validation & Screening Archives (`data/`):** Rabby & Li (2020) Chittagong Hilly Areas landslide inventory, EOS-RS December 2021 Malaysia Sentinel-1 Flood Proxy Map, UNOSAT May–June 2017 Bangladesh flood extents, BARC national hazard polygons, and GLIDE disaster records.

---

## Methodological Principle

Spatial and hydrological overlap in PCHZ Classes 3 (direct foothill–floodplain interface, ≤ 90 m) and 4 (hydrologically coupled upslope cascading zone) is interpreted strictly as an indicator of **potential cascading-hazard exposure** and is not treated as proof that an individual landslide caused downstream flooding without independent field evidence.
