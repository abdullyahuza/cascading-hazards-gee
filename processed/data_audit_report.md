# Local Geospatial Data Audit & Study-Area Screening Report

Generated automatically by `scripts/prepare_local_data.py` from the local datasets in `data/`.

## 1. Bangladesh: Chittagong Hilly Areas (CHA) Landslide Inventory (Rabby & Li, 2020)
- **Total landslide points:** 730 (reprojected from `EPSG:32646` UTM Zone 46N to `EPSG:4326` WGS84).
- **Data-cleaning fixes applied:** 14 date typos (`13/06/207` -> `2017-06-13`, all in Rangamati) and 5 trigger typos (`Rianfall`, `Hill cutting`, `Construction Axtivities`).
- **June 2017 monsoon episode (11–20 Jun 2017):** 286 mapped landslides (279 on 13 & 15 Jun 2017 alone).
- **Overall WGS84 extent:** `[91.578441, 20.870397, 92.538984, 23.670312]`

### Distribution by District
| District | Total Landslides | June 2017 Event | WGS84 BBox `[W, S, E, N]` |
|---|---:|---:|---|
| Chittagong | 208 | 28 | `[91.578, 22.345, 92.125, 22.832]` |
| Rangamati | 193 | 160 | `[91.984, 22.198, 92.535, 23.67]` |
| Cox's Bazar | 124 | 0 | `[91.978, 20.87, 92.293, 21.439]` |
| Bandarban | 118 | 91 | `[92.209, 21.55, 92.539, 22.234]` |
| Khagrachari | 87 | 7 | `[91.756, 22.775, 92.039, 23.62]` |

### Failure Types
| Failure Type | Count | Share (%) |
|---|---:|---:|
| Slide | 285 | 39.0% |
| Flow | 230 | 31.5% |
| Fall | 87 | 11.9% |
| Unrecognized | 77 | 10.5% |
| Complex | 34 | 4.7% |
| Topple | 17 | 2.3% |

## 2. Bangladesh Flood Reference Datasets
- **BARC National Flood Hazard Map:** 4440 polygons nationwide.
- **BARC categories in southeastern districts (Chittagong/Cox's Bazar/CHT):**
  - `Not Flood Prone`: 111 polygons
  - `Moderate Flash Flooding`: 62 polygons
  - `Severe Tidal Surge`: 43 polygons
- **UNOSAT Cyclone Mora (30 May – 1 Jun 2017) water/saturated-soil layers:**
  - `ST_20170530_chittagong_SatelliteDetectedWaterAndSaturatedWetSoil.shp`: **29,524** polygons, bbox `[89.4496, 21.2168, 92.1074, 22.6467]`
  - `TX_20170601_CoxsBazar_SatelliteDetectedWaterAndSaturatedWetSoil.shp`: **17,782** polygons, bbox `[91.8552, 21.3697, 92.2176, 21.7778]`

## 3. Malaysia: Study-Area Screening (EOS-RS Dec 2021 FPM & GLIDE Events)
- **EOS-RS Dec 2021 Sentinel-1 Flood Proxy Map:** 6,778 polygons, bbox `[100.8913, 1.8153, 103.4754, 6.4048]`.
- **GLIDE Malaysia Catalog:** 59 total disaster records (note: `datasource.csv` cited 112 lines due to multi-line quoted text fields), of which **50** are hydro-meteorological (`FL`, `LS`, `SL`, `TC`, `ST`).

### Candidate Study-Area Screening Against EOS-RS Dec 2021 Flood Proxy Map
| Candidate Catchment | EOS-RS Dec 2021 Flood Polygons | Screening Verdict |
|---|---:|---|
| Hulu Langat / Langat Basin (Selangor) | 977 | **Selected primary case area** (strongest Dec 2021 flood signal + documented landslides + manageable catchment) |
| Batang Kali / Ulu Selangor (Selangor) | 37 | Secondary / sensitivity site (Dec 2022 landslide; limited Dec 2021 flood extent) |
| Cameron Highlands (Pahang) | 0 | Excluded for Dec 2021 event (0 FPM polygons; steep terrain radar shadow) |
| Gunung Jerai / Yan (Kedah) | 0 | Alternative historical cascade event (18 Aug 2021 mud-flood; outside Dec 2021 FPM) |

### Documented Coupled Landslide–Flood Events in Malaysia GLIDE Catalog
| GLIDE ID | Date | Type | Location | Summary |
|---|---|---|---|---|
| `LS-2025-000165-MYS` | 2025-09-13 | land slide | Sabah state | Heavy rainfall from 13-15 September triggered flash floods and landslides, impacting the cities of Kota Kinabalu, Papar,... |
| `FL-2025-000039-MYS` | 2025-03-08 | flood | Beaufort, Membakut, Keningau, Sook, Tenom, and Kemabong. Sabah | Severe flooding in Sabah began on 8 March 2025, escalating rapidly due to continuous heavy rainfall. Over the past sever... |
| `FL-2021-000126-MYS` | 2021-08-26 | flood | See summary | Yan District in Kedah State was faced with a flash flood from the foothill of Mount Jerai (Gunung Jearai). The flash flo... |
| `FL-2017-000166-MYS` | 2017-11-05 | flood | See summary | Heavy rain has been affecting Malaysia over the past few days, causing floods and landslides. According to media, as of ... |
| `TC-2001-000798-MYS` | 2001-12-26 | tropical cyclone | Johor | Tropical Storm "Vamei" which developed over South China Sea just southeast of Johor causing strong wind and a disastrous... |

## 4. Exported Analysis-Ready Files (`processed/` & `processed/gee_uploads/`)
- **GEE Table Upload ready (`processed/gee_uploads/`):**
  - `bgd_cha_landslides_wgs84_shp.zip` or `bgd_cha_landslides_wgs84.csv` — All 730 CHA landslides (WGS84).
  - `bgd_cha_landslides_jun2017_wgs84_shp.zip` or `bgd_cha_landslides_jun2017_wgs84.csv` — June 2017 event subset (286 points).
  - `mys_eos_rs_dec2021_flood_shp.zip` — Single-layer Malaysia EOS-RS Dec 2021 flood polygons.
  - `bgd_unosat_chittagong_20170530_shp.zip` — Single-layer UNOSAT Chittagong May 2017 water/wet-soil polygons.
  - `bgd_unosat_coxsbazar_20170601_shp.zip` — Single-layer UNOSAT Cox's Bazar Jun 2017 water/wet-soil polygons.
- **General GIS / Audit copies (`processed/`):**
  - `bgd_cha_landslides_wgs84.csv` / `.geojson`, `bgd_cha_landslides_jun2017_wgs84.geojson`, `mys_glide_hydro_events.csv` / `.geojson`, `study_area_screening.json`.
