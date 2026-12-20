# Rainfall-Induced Landslides and Cascading Floods in Malaysia and Bangladesh: A Comparative Google Earth Engine-Based Framework

## Abstract

Extreme monsoonal rainfall can simultaneously trigger hillslope instability and downstream flooding within the same drainage basin. Despite this shared hydro-meteorological driver, landslides and floods are commonly analyzed in isolation, and uneven access to local hazard inventories complicates cross-regional assessment. This study develops and evaluates a six-stage, open-data comparative framework in Google Earth Engine (GEE) for analyzing rainfall-induced landslides, hillslope-to-channel drainage connectivity, satellite-observed flood extent, and potential cascading-hazard zones across two contrasting monsoon-affected settings: the Hulu Langat and Langat River Basin in Malaysia (3,709.3 km², December 2021 Tropical Depression 29W event) and the Chattogram–Rangamati–Bandarban corridor of the Chittagong Hilly Areas (CHA) in Bangladesh (21,914.1 km², June 2017 extreme monsoon event).

All processing relies on openly accessible Earth-observation datasets (CHIRPS Daily, GPM IMERG v07, Copernicus GLO-30 DEM, MERIT Hydro, HydroBASINS, Sentinel-1 IW GRD, Sentinel-2 SR, ESA WorldCover, and JRC Global Surface Water), validated against audited historical records (730 CHA landslides including 286 during June 2017 after correcting 14 source date errors; 57 open NASA/GLIDE landslide points in Hulu Langat; EOS-RS December 2021 and UNOSAT May 2017 flood reference maps). A 2 × 2 cross-regional experiment contrasts a shared inventory-free baseline (Tier A slope-gated Stream Power Multi-Criteria Index, MCI) against a locally calibrated configuration (Tier B Random Forest and regionally tuned same-orbit Sentinel-1 VH criteria) to evaluate workflow transferability.

Results show distinct rainfall conditioning regimes across the two sites. Malaysia experienced an intense convective storm burst (GPM IMERG 296.4 mm versus CHIRPS 209.1 mm; 14-day antecedent rainfall 138.4 mm), whereas southeastern Bangladesh experienced prolonged pre-conditioning following Cyclone Mora (453.4 mm 14-day antecedent rainfall preceding the 292.7 mm June 2017 event). Inventory-calibrated Random Forest susceptibility achieved strong holdout performance in both countries (AUC = 0.856 in Malaysia; AUC = 0.854–0.893 in Bangladesh). By contrast, the inventory-free Tier A MCI achieved moderate discrimination on natural monsoonal hillslopes in Bangladesh (AUC = 0.685) but underperformed in urbanized Selangor (AUC = 0.426), where documented failures cluster along engineered suburban and roadside cut-slopes rather than remote forested ridges. Locally tuned Potential Cascading-Hazard Zonation (PCHZ) concentrated 43.9% of Malaysian landslides within 8.2% of the basin (5.4× spatial enrichment; 48.0 km² of hydrologically coupled cascading zones) and 69.6% of Bangladesh landslides within 13.5% of the corridor (5.2× enrichment; 471.2 km² of coupled zones and 56.6 km² of foothill–floodplain interface). Same-orbit dual-VH Sentinel-1 flood mapping achieved higher agreement over Bangladesh's open alluvial valleys (431.0 km², Precision = 0.292, F1 = 0.196 against two-week-earlier UNOSAT wet-soil/water extent) than over urbanized and forested Hulu Langat (2.5–4.1 km², F1 ≤ 0.002 against InSAR coherence-derived EOS-RS maps), identifying urban double-bounce and canopy attenuation as a practical boundary on GRD amplitude transferability.

**Keywords:** Cascading hazards; Rainfall-induced landslides; Sentinel-1 flood mapping; Drainage connectivity; Google Earth Engine; Transferability; Malaysia; Bangladesh

## 1. Introduction

### 1.1 Background

Extreme rainfall can trigger several interacting hazards within the same catchment. On steep terrain, prolonged antecedent moisture and intense storm bursts increase pore-water pressure and reduce shear strength, leading to slope failures and debris flows. Simultaneously, the same rainfall episode increases surface runoff, river discharge, and downstream floodplain inundation. Where slope failures occur close to incised rivers or drainage channels, mobilized sediment and debris can alter local channel conveyance and intensify downstream muddy flooding. Although these processes do not always form a direct, field-verified causal chain, they interact as part of a rainfall-driven cascading hazard system.

This problem is directly relevant to both Malaysia and Bangladesh. Malaysia experiences recurrent rainfall-induced slope failures and flash floods across steep granitic foothills and rapidly urbanizing valley corridors. Previous Malaysian studies demonstrate that antecedent rainfall, terrain morphology, land cover, and vegetation disturbance strongly govern landslide occurrence and hazard zonation (Lee et al., 2014; Zulmuji & Mansor, 2025). Recent work has also demonstrated satellite-based flood mapping and Google Earth Engine (GEE) workflows for post-event flood and landslide diagnostics (Mansor et al., 2026; Zaręba et al., 2026).

In southeastern Bangladesh, intense southwest monsoonal rainfall interacts with unconsolidated Tertiary hill formations, widespread hill-cutting, and densely populated alluvial floodplains across Cox's Bazar and the wider Chattogram region. Geospatial research in Bangladesh has integrated rainfall thresholds, landslide susceptibility modeling, and early-warning concepts in Cox's Bazar and Chattogram (Ahmed et al., 2020; Alam et al., 2023), supported by multi-year landslide inventories (Rabby & Li, 2020). Parallel flood research has shown that Sentinel-1 Synthetic Aperture Radar (SAR) processed in GEE supports rapid inundation mapping using open satellite archives (Uddin et al., 2025).

### 1.2 Research Problem and Gap

Landslides and floods are commonly studied as separate hazards. Landslide studies typically emphasize susceptibility zonation, rainfall intensity–duration thresholds, or local slope stability, whereas flood studies examine inundation extent, runoff, or river discharge independently. This separation overlooks situations in which a single rainfall episode affects hillslopes, drainage pathways, and downstream floodplains within a connected catchment. The central analytical challenge is not to assume that every landslide causes a flood, but rather to determine where rainfall-induced slope instability, drainage connectivity, and observed flood extent are sufficiently connected in space and time to indicate potential cascading-hazard conditions.

A second challenge is data asymmetry across study regions. Detailed landslide inventories, dense rain-gauge networks, and local hydrometric records are rarely available at comparable quality across countries. Cloud-based open Earth-observation platforms such as GEE offer a transparent foundation for comparative assessment, yet few studies systematically test which components of an integrated landslide–flood workflow transfer directly between contrasting monsoon environments and which require local calibration.

### 1.3 Aim, Objectives, and Research Questions

The aim of this study is to develop and evaluate a comparative open-data geospatial framework in Google Earth Engine for assessing rainfall-induced landslides and potential cascading flood processes in selected study areas in Malaysia and Bangladesh. The specific research objectives (RO) and corresponding research questions (RQ) are summarized in Table 1.

**Table 1.** Research objectives and corresponding research questions.

| Research Objective | Research Question |
|---|---|
| RO1. To assess rainfall, terrain, land-cover, and drainage conditions associated with landslide and flood events in Malaysia and Bangladesh. | RQ1. Which rainfall and environmental conditions are associated with landslide and flood events in the selected study areas? |
| RO2. To identify potential cascading-hazard zones where landslide-prone slopes, drainage pathways, and flood-affected areas intersect. | RQ2. Where do landslide-prone slopes, drainage networks, and flood-affected areas intersect? |
| RO3. To compare the transferability of the Google Earth Engine-based workflow between Malaysia and Bangladesh. | RQ3. Which workflow components are transferable between both countries, and which require local adjustment? |

### 1.4 Study Scope and Non-Causality Principle

This study focuses on documented historical extreme rainfall events rather than real-time operational forecasting. Methodologically, it maintains a clear distinction among isolated landslide-prone slopes, isolated flood-affected zones, direct foothill–floodplain interface zones, and hydrologically coupled potential cascading-hazard zones. Spatial or hydrological overlap is interpreted strictly as an indicator of potential cascading-hazard exposure and is not presented as proof that an individual landslide caused downstream flooding unless supported by independent field evidence.

## 2. Study Areas and Historical Event Selection

Candidate study areas in Malaysia (Cameron Highlands, Hulu Langat, Batang Kali, and Gunung Jerai) and Bangladesh (Cox's Bazar and the wider Chattogram hilly region) were screened empirically against locally archived open hazard datasets prior to final selection (Figure 1).

### 2.1 Malaysia: Hulu Langat and Langat River Basin (December 2021)

Screening the Earth Observatory of Singapore (EOS-RS) Sentinel-1 Flood Proxy Map (6,778 polygons covering 100.89°–103.48°E, 1.82°–6.40°N) for the 17–21 December 2021 storm associated with Tropical Depression 29W (GLIDE FL-2021-000209-MYS, with over 316 mm recorded in 24 h in Klang/Selangor) produced a clear empirical differentiation across candidate catchments. The Hulu Langat and Langat River Basin (101.65°–102.05°E, 2.85°–3.30°N; HydroBASINS Level-10 domain of 3,709.3 km²) intersected 977 EOS-RS flood polygons along valley corridors (Sungai Lui, Batu 14–18, Taman Sri Nanding, and Kajang) immediately downstream of steep granitic Titiwangsa Range headwaters where rainfall-induced slope failures occurred during the same storm. In addition, the catchment contains 57 open historical landslide records from the NASA Global Landslide Catalog and verified GLIDE events (Hulu Langat 2011, Bukit Antarabangsa 2008, and Highland Towers 1993). By comparison, Batang Kali intersected only 37 EOS-RS December 2021 polygons (with its major landslide occurring in December 2022), while Cameron Highlands and Gunung Jerai contained zero December 2021 flood polygons (Gunung Jerai's debris-flow flood occurred in August 2021). Hulu Langat was therefore selected as the Malaysian case area.

### 2.2 Bangladesh: Chattogram–Rangamati–Bandarban Corridor (June 2017)

Auditing the Rabby & Li (2020) Chittagong Hilly Areas (CHA) landslide inventory (730 points reprojected from WGS84 UTM Zone 46N to WGS84) revealed two important characteristics. First, 14 Rangamati entries carried a date entry error ("13/06/207") corresponding to the 13 June 2017 monsoon disaster, alongside minor trigger spelling inconsistencies. After cleaning, the 11–20 June 2017 monsoon episode accounted for 286 mapped landslides (279 on 13 and 15 June alone): 160 in Rangamati, 91 in Bandarban, 28 in Chattogram, and 7 in Khagrachari, whereas Cox's Bazar contained 124 historical records (2010–2015) but none from June 2017. Second, slides (285; 39.0%) and flows (230; 31.5%) represented 70.5% of all 730 mapped failures, highlighting high mobility and sediment delivery potential into adjacent valley channels. Furthermore, Cyclone Mora made landfall two weeks prior (30 May–1 June 2017), leaving extensive saturated soils and flooded lowlands mapped by UNOSAT (29,524 polygons in Chittagong and 17,782 in Cox's Bazar). The Chattogram–Rangamati–Bandarban corridor (91.55°–92.56°E, 21.50°–23.15°N; HydroBASINS Level-9 domain of 21,914.1 km², containing 631 CHA landslide points) during the June 2017 monsoon event was consequently selected as the Bangladesh case area (Table 2).

**Table 2.** Characteristics of the selected case study areas and target historical events.

| Attribute | Malaysia Case Area | Bangladesh Case Area |
|---|---|---|
| Study Area | Hulu Langat / Langat River Basin (Selangor) | Chattogram–Rangamati–Bandarban CHA Corridor |
| Catchment Domain | 3,709.3 km² (HydroBASINS Level 10) | 21,914.1 km² (HydroBASINS Level 9) |
| Target Rainfall Event | Tropical Depression 29W (16–23 Dec 2021) | Southwest Monsoon Depression (11–18 Jun 2017) |
| Geomorphic Setting | Steep forested granitic foothills draining into urbanized valleys | Folded unconsolidated Tertiary hills with hill-cutting draining to alluvial plains |
| Landslide Validation Data | NASA Global Landslide Catalog + GLIDE (n = 57 in AOI) | Rabby & Li (2020) cleaned CHA inventory (n = 631 in AOI; 286 in Jun 2017) |
| Flood Validation Data | EOS-RS Sentinel-1 ARIA FPM (21 Dec 2021; 977 polygons) | UNOSAT Cyclone Mora S1 water/wet soil (30 May 2017) |

[[FIGURE_2]]

## 3. Data and Methods

### 3.1 Open Geospatial Datasets

All primary environmental processing was implemented in Google Earth Engine at a harmonized 30 m spatial resolution aligned to the Copernicus GLO-30 Digital Elevation Model (DEM), complemented by locally archived reference layers uploaded as validation tables (Table 3).

**Table 3.** Open Earth-observation and validation datasets used in the comparative GEE framework.

| Stage | Dataset | Resolution | Analytical Role | Principal Limitation |
|---|---|---|---|---|
| 1 | CHIRPS Daily v2.0 | ~5.5 km / Daily | Event total, peak 24 h and 72 h rainfall, 7-, 14-, and 30-day antecedent rainfall | Gauge-infrared blending can smooth localized convective peaks |
| 1 | GPM IMERG v07 | ~11 km / 30-min | Sub-daily convective event accumulation cross-check | Coarser spatial footprint relative to small headwater basins |
| 2–4 | Copernicus DEM GLO-30 | 30 m / Static | Elevation, slope, aspect, curvature, Stream Power Index, SAR slope mask | Static terrain does not capture post-acquisition local hill-cutting |
| 2–3 | MERIT Hydro v1.0.1 | ~90 m / Static | Upstream drainage area, HAND, perennial channel network | DEM-derived drainage differs from engineered urban stormwater drains |
| 0, 5 | WWF HydroBASINS L9/L10 | Vector basins | Catchment domain delineation and sub-basin aggregation | Generalized divides across low-relief coastal margins |
| 2 | Sentinel-2 SR Harmonized | 10–20 m / 5-day | Pre-event cloud-masked median NDVI and NDMI | Persistent monsoon cloud cover necessitates multi-month compositing |
| 2 | ESA WorldCover v200 | 10 m / 2021 | Ordinal land-cover disturbance weights and water masking | Single 2021 epoch applied retrospectively to 2017 Bangladesh event |
| 4 | Sentinel-1 IW GRD | 10 m / 6–12 day | Same-orbit VH backscatter change and specular water detection | Amplitude-only GRD loses sensitivity under urban double-bounce and closed canopy |
| 4 | JRC Global Surface Water v1.4 | 30 m / 1984–2021 | Permanent surface water mask (occurrence ≥ 80%) | Static historical water occurrence baseline |
| 2 | CHA & NASA Landslide Inventories | Point records | Susceptibility training, AUC-ROC testing, and capture validation | Point centroids rather than full scar polygons; reporting bias in open catalogs |
| 4 | EOS-RS FPM & UNOSAT 2017 | 30 m / Vector | Independent validation of satellite-detected flood extents | EOS-RS uses InSAR coherence (SLC); UNOSAT precedes Jun 13 storm by two weeks |

### 3.2 Six-Stage Comparative Google Earth Engine Framework

The comparative pipeline integrates six sequential stages (Figure 2), allowing identical processing logic to run across both study areas while explicitly separating shared baseline parameters from regionally calibrated adjustments.

[[FIGURE_1]]

#### Stage 1: Rainfall Conditioning

For each target event window, daily CHIRPS precipitation yields event total rainfall ($P_{\text{ev}}$), peak 24 h rainfall ($P_{24}$), rolling 72 h peak rainfall ($P_{72}$), and pre-event antecedent totals over 7, 14, and 30 days ($P_{\text{ant},7}$, $P_{\text{ant},14}$, $P_{\text{ant},30}$), cross-checked against GPM IMERG v07 accumulations. Using robust 2nd–98th percentile min–max normalization, the composite Rainfall Conditioning Index ($R_{\text{norm}} \in [0, 1]$) is defined as:

[[EQUATION_1]]

#### Stage 2: Two-Tier Landslide Susceptibility

Ten environmental conditioning factors were computed at 30 m: elevation, slope ($\beta$), aspect, Laplacian curvature magnitude ($\kappa$), Topographic Wetness Index (TWI), Stream Power Index (SPI), distance to perennial drainage ($D_{\text{ch}}$), pre-event Sentinel-2 NDVI and NDMI, and ordinal ESA WorldCover disturbance weights ($W_{\text{LC}}$). Native Copernicus DEM projection was preserved prior to terrain derivation to avoid mosaic projection distortion.

To evaluate transferability under inventory asymmetry, two susceptibility tiers were implemented. Tier A is an inventory-free, physics-informed Multi-Criteria Index ($S_{\text{MCI}}$) combining strictly monotonic hillslope instability indicators—normalized slope, SPI, curvature, vegetation disturbance ($1 - \text{NDVI}$), and land-cover disturbance—multiplied by a soft slope ramp $g(\beta) = \min(\beta / 8^\circ, 1)$ to suppress flat alluvial floodplains and percentile-rescaled to $[0, 1]$:

[[EQUATION_2]]

Tier B is an inventory-calibrated 150-tree Random Forest classifier ($S_{\text{RF}}$) trained on 70% of positive landslide points and terrain-stratified pseudo-absences (buffered at least 500 m from mapped failures) across all ten predictors. Both tiers were evaluated identically using trapezoidal Area Under the Receiver Operating Characteristic Curve (AUC-ROC) on the 30% independent holdout split.

#### Stage 3: Hillslope-to-Drainage Connectivity

To evaluate whether unstable hillslopes can transmit sediment or runoff into downstream drainage pathways, MERIT Hydro upstream area ($A_{\text{up}}$) and Height Above Nearest Drainage (HAND) were combined with Copernicus DEM slope ($S = \tan\beta$, clamped to $[0.005, 1.0]$) in a GEE adaptation of the Borselli and Cavalli Index of Connectivity (Borselli et al., 2008; Cavalli et al., 2013):

[[EQUATION_3]]

where $D_{\text{ch}}$ is Euclidean distance to the nearest perennial drainage channel ($A_{\text{up}} \ge 1.0\text{ km}^2$ default; $0.75\text{ km}^2$ Malaysia tuned; $1.5\text{ km}^2$ Bangladesh tuned) and $W = \text{clamp}(1 - 0.85\,\text{NDVI}, 0.15, 1.0)$ represents surface roughness impedance. A composite Drainage Connectivity Index ($C_{\text{norm}} \in [0, 1]$) blends normalized IC, exponential channel proximity ($\lambda_d = 500\text{ m}$), and exponential HAND decay ($\lambda_h = 30\text{ m}$):

[[EQUATION_4]]

#### Stage 4: Same-Orbit Dual-VH Sentinel-1 Flood Extent and Validation

Cloud-penetrating flood detection used Sentinel-1 IW GRD VH-polarized imagery (10 m) smoothed with a 50 m circular focal median filter. An initial baseline configuration (v1) that merged ascending and descending passes with unimodal Otsu thresholding introduced look-angle artifacts and clamped thresholds at $-1.2\text{ dB}$, substantially over-predicting inundation. The refined v2 procedure computes backscatter change strictly within the same orbit pass (ascending paired with ascending; descending paired with descending) before combining passes:

[[EQUATION_5]]

Open floodwater pixels within floodable terrain ($\beta \le \beta_{\max}$ and JRC permanent water occurrence $< 80\%$) must satisfy a dual physical criterion: a same-orbit backscatter drop ($\Delta\sigma^0 \le -2.5\text{ dB}$ default; $-3.0\text{ dB}$ Malaysia tuned; $-2.5\text{ dB}$ Bangladesh tuned) together with a low specular event VH ceiling ($\sigma^0_{\text{ev}} \le -18.5\text{ dB}$ default; $-19.5\text{ dB}$ Malaysia tuned; $-19.0\text{ dB}$ Bangladesh tuned) to exclude bright urban building backscatter fluctuations, followed by an 8-pixel minimum connected-component filter. Pixel-wise Precision, Recall, F1-score, Intersection-over-Union (IoU), and Cohen's $\kappa$ were evaluated strictly inside the intersection of each study basin and the reference flood map swath.

#### Stage 5: Potential Cascading-Hazard Zonation and Capture Enrichment

Flood-coupling proximity $F_{\text{prox}} = \exp(-D_{\text{flood}} / 1000)$ was integrated with Stages 1–3 into the continuous Cascading-Hazard Potential Index (CHPI):

[[EQUATION_6]]

and segmented into five non-causal Potential Cascading-Hazard Zonation (PCHZ) classes (Table 4). To directly test inventory-free versus inventory-calibrated transferability in Stage 6, the shared default mode uses Tier A ($S_{\text{active}} = S_{\text{MCI}}$), whereas the locally tuned mode uses Tier B ($S_{\text{active}} = S_{\text{RF}}$). Empirical landslide capture rates (percentage of mapped landslides falling inside high-hazard hillslopes C1+C3+C4 and coupled zones C3+C4) and spatial enrichment ratios (percentage of landslides captured divided by percentage of basin area) were computed to quantify real-world hazard concentration.

**Table 4.** Operational decision rules for the five-class Potential Cascading-Hazard Zonation (PCHZ).

| Class | Zone Label | Operational Criterion | Interpretation |
|---|---|---|---|
| 0 | Low / Background | Does not satisfy Classes 1–4 | Low modeled slope instability and no detected flood |
| 1 | Isolated Landslide-Prone Slope | High susceptibility ($S_{\text{active}} \ge \tau_s$, $\beta \ge 8^\circ$), decoupled from flood | Hillslope hazard largely decoupled from observed flood |
| 2 | Isolated Flood-Affected Zone | Detected Sentinel-1 open floodwater | Lowland inundation without adjacent unstable hillslope |
| 3 | Direct Foothill–Floodplain Interface | High susceptibility within $\le 90\text{ m}$ of observed floodwater | Hillslope toe directly abutting inundated valley floor |
| 4 | Hydrologically Coupled Cascading Zone | High susceptibility ($> 90\text{ m}$ from flood), high connectivity ($C_{\text{norm}} \ge 0.55$), and within flood-coupled sub-basin or $\le 1\text{ km}$ of flood | Priority upslope corridor hydrologically connected to downstream flooding |

## 4. Results

### 4.1 Hydro-Meteorological Drivers, Susceptibility, and Flood Validation

Table 5 and Figure 3 present the verified comparative outputs across both study areas and parameter modes from the 2 × 2 transferability experiment.

[[FIGURE_3]]

**Table 5.** Comparative Stage 1 (rainfall), Stage 2 (susceptibility), and Stage 4 (Sentinel-1 flood) metrics across Malaysia and Bangladesh (v2 calibrated framework).

| Case Area | Mode | AOI (km²) | CHIRPS Mean / P90 (mm) | Peak 24 h (mm) | 14 d Ant. (mm) | IMERG Mean (mm) | n | MCI AUC | RF AUC | Δσ⁰ Thresh (dB) | Flood Area (km²) | Flood Val. (Prec / Rec / F1 / IoU / κ) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| Malaysia (Hulu Langat) | Default | 3,709.3 | 209.1 / 248.5 | 96.1 | 138.4 | 296.4 | 57 | 0.426 | 0.782 | -2.5 | 4.09 | 0.003 / 0.001 / 0.002 / 0.001 / 0.000 |
| Malaysia (Hulu Langat) | Tuned | 3,709.3 | 209.1 / 248.5 | 96.1 | 138.4 | 296.4 | 57 | 0.426 | 0.856 | -3.0 | 2.52 | 0.002 / 0.000 / 0.001 / 0.000 / -0.001 |
| Bangladesh (CHA) | Default | 21,914.1 | 292.7 / 358.8 | 164.4 | 453.4 | 334.1 | 631 | 0.685 | 0.893 | -2.5 | 455.31 | 0.282 / 0.150 / 0.196 / 0.108 / 0.134 |
| Bangladesh (CHA) | Tuned | 21,914.1 | 292.7 / 358.8 | 164.4 | 453.4 | 334.1 | 631 | 0.685 | 0.854 | -2.5 | 430.99 | 0.292 / 0.147 / 0.196 / 0.109 / 0.136 |

Three main empirical patterns emerge from Stages 1 through 4. First, rainfall regimes differ markedly between the two events, as illustrated by the 38-day basin-mean daily CHIRPS hydrographs (Figure 4). During Malaysia's December 2021 storm, pre-event daily totals remained moderate (cumulative 38-day total 584 mm) before Tropical Depression 29W delivered a sharp three-day burst of 172.3 mm across 16–18 December (peaking at 69.8 mm on 17 December and 56.6 mm on 18 December), while GPM IMERG (296.4 mm) exceeded CHIRPS (209.1 mm) by 41.8%, reflecting intense localized convection under moderate 14-day antecedent wetness (138.4 mm). In contrast, Bangladesh's June 2017 CHA corridor exhibits a clear double-peak monsoonal regime totaling 838 mm over 38 days: Cyclone Mora delivered 290.5 mm over 29 May–2 June (peaking at 97.0 mm on 30 May and 98.6 mm on 1 June), followed by sustained wet conditions (20.5–28.2 mm/day on 7–10 June; 453.4 mm 14-day antecedent load, 3.3× Malaysia's) that saturated slopes prior to the 12–13 June storm burst (95.1 mm on 12 June and 78.5 mm on 13 June, coinciding with 257 mapped landslides in Rangamati and Bandarban).

[[FIGURE_5]]

Second, landslide susceptibility exhibits a pronounced divergence between inventory-free and inventory-calibrated modeling. Locally trained Tier B Random Forest achieved consistently high holdout discrimination in both countries (AUC = 0.856 in Malaysia; AUC = 0.854–0.893 in Bangladesh). Conversely, the inventory-free Tier A MCI achieved moderate baseline discrimination in Bangladesh (AUC = 0.685) but performed below random chance in Malaysia (AUC = 0.426).

Third, same-orbit dual-VH Sentinel-1 flood mapping behaved differently across the two valley environments. Over Bangladesh's broad alluvial floodplains, the algorithm delineated 431.0–455.3 km² of open inundation, reaching Precision = 0.292, F1 = 0.196, IoU = 0.109, and κ = 0.136 against UNOSAT's two-week-earlier Cyclone Mora water and saturated-soil reference. Over densely urbanized and rainforest-covered Hulu Langat, strict open-water VH criteria mapped 2.52–4.09 km² of unobstructed valley water but achieved minimal overlap (F1 ≤ 0.002) with the EOS-RS Flood Proxy Map.

### 4.2 Potential Cascading-Hazard Zonation, Spatial Distribution, and Sub-Basin Hotspots

Table 6 reports the basin-wide 30 m spatial distribution of all five PCHZ classes and the empirical landslide capture rates across both countries and calibration modes.

**Table 6.** Stage 5 Potential Cascading-Hazard Zonation (PCHZ) area breakdown (km² and % of AOI) and empirical landslide capture enrichment.

| Case Area | Mode (Tier) | C0: Low / Background | C1: Isolated Landslide | C2: Isolated Flood | C3: Direct Interface | C4: Coupled Cascading | Landslides in C1+C3+C4 (Enrich.) | Landslides in C3+C4 (Enrich.) |
|---|---|---|---|---|---|---|---|---|
| Malaysia (3,709.3 km²) | Default (MCI) | 2,369.5 (63.9%) | 1,222.2 (32.9%) | 5.57 (0.15%) | 0.47 (0.01%) | 95.10 (2.56%) | 26.3% (0.74×) | 10.5% (4.1×) |
| Malaysia (3,709.3 km²) | Tuned (RF) | 3,386.7 (91.3%) | 254.05 (6.85%) | 3.58 (0.10%) | 0.61 (0.02%) | 47.96 (1.29%) | 43.9% (5.4×) | 7.0% (5.4×) |
| Bangladesh (21,914.1 km²) | Default (MCI) | 14,957.6 (68.3%) | 4,738.6 (21.6%) | 657.11 (3.00%) | 36.29 (0.17%) | 1,469.26 (6.70%) | 52.0% (1.8×) | 13.2% (1.9×) |
| Bangladesh (21,914.1 km²) | Tuned (RF) | 18,273.8 (83.4%) | 2,427.7 (11.1%) | 629.57 (2.87%) | 56.63 (0.26%) | 471.20 (2.15%) | 69.6% (5.2×) | 11.9% (4.9×) |

Local RF calibration markedly tightened high-hazard footprints while improving empirical landslide capture in both basins (Figure 3c–d). In Malaysia, high-hazard hillslope zones (C1+C3+C4) narrowed from 35.5% to 8.16% of the basin (302.6 km²) while capture increased from 26.3% to 43.9%, corresponding to a 5.4× spatial enrichment ratio; coupled interface and cascading zones (C3+C4) covered 48.6 km² (1.31% of the basin) and captured 7.0% of mapped landslides (5.4× enrichment). In Bangladesh, high-hazard hillslope zones narrowed from 28.5% to 13.49% of the corridor (2,955.5 km²) while landslide capture rose from 52.0% to 69.6% (5.2× enrichment), identifying 56.6 km² of direct foothill–floodplain interface (C3) and 471.2 km² of hydrologically coupled upslope cascading zones (C4), which together covered 2.41% of the corridor and captured 11.9% of CHA landslides (4.9× enrichment).

Figure 5 maps the resulting v2 locally tuned PCHZ and continuous CHPI spatial distributions overlaid with HydroBASINS sub-basin divides, and Table 7 ranks the top five cascading-hazard hotspot sub-basins in each country by combined coupled hazard area (C3+C4). Contrasting spatial concentration regimes emerge between the two monsoon settings. In Malaysia (21 HydroBASINS Level-10 sub-basins aggregated at 30 m; area-weighted mean CHPI = 0.332, peak sub-basin CHPI = 0.395), cascading-hazard potential is tightly concentrated in the southern and central foothill–valley transition: the top five sub-basins (28.9% of domain area) account for **73.8%** (39.21 km² of 53.10 km²) of all coupled C3+C4 zones, and the top ten capture 99.8%. Specifically, sub-basin 4101604580 exhibits the highest coupled cascading extent (9.86 km²; 5.4% of sub-basin area) and highest mean RF susceptibility (0.68), 4101604630 records the highest mean CHPI (0.40) along the central Hulu Langat–Kajang foothill corridor, and 4101165060 concentrates 64.5% of the basin's direct foothill–floodplain interface (C3 = 0.40 km²) alongside 2.36 km² of open floodwater.

In Bangladesh (72 HydroBASINS Level-9 sub-basins aggregated at 60 m for regional mapping; area-weighted mean CHPI = 0.373, peak sub-basin CHPI = 0.548), cascading-hazard exposure is much more broadly dispersed across the folded Tertiary hill belts and incised river valleys: the top five sub-basins (19.5% of domain area) account for **31.0%** (34.77 km² of 112.34 km² at 60 m) of coupled C3+C4 zones, and the top ten capture 47.2%. Highest coupled totals occur in northern Khagrachari (4090983870, 10.94 km²; 4090988770, 6.96 km² with 26.99 km² of valley floodwater and 2.53 km² of direct C3 interface), central Rangamati (4090993180, 6.50 km² including 2.39 km² C3 interface), the Rangamati–Bandarban divide (4090994890, 5.33 km²), and Bandarban (4091004220, 5.05 km², which independently intersects 87 mapped CHA landslides including 78 from the June 2017 event). Regional 60 m aggregation smooths localized steep-slope pixels relative to the native 30 m basin totals in Table 6 while preserving consistent sub-basin prioritization across the 21,914 km² corridor.

[[FIGURE_6]]

**Table 7.** Top-five ranked HydroBASINS cascading-hazard hotspot sub-basins in Malaysia (Level 10, 30 m; n = 21) and Bangladesh (Level 9, 60 m; n = 72) under the v2 locally tuned framework, ranked by combined coupled zone area (C3+C4).

| Country (Rank) | HYBAS_ID | Sub-Basin Area (km²) | CHIRPS Event (mm) | Mean RF Susc. | Mean Conn. | Mean CHPI | C2 Flood (km²) | C3 Interface (km²) | C4 Coupled (km²) | Total C3+C4 (km² / % Area) |
|---|---|---|---|---|---|---|---|---|---|---|
| Malaysia (#1) | 4101604580 | 183.4 | 172.7 | 0.68 | 0.42 | 0.37 | 0.02 | 0.00 | 9.85 | 9.86 (5.4%) |
| Malaysia (#2) | 4101165010 | 297.8 | 185.5 | 0.48 | 0.38 | 0.32 | 0.14 | 0.08 | 8.46 | 8.54 (2.9%) |
| Malaysia (#3) | 4101164970 | 272.2 | 223.1 | 0.41 | 0.39 | 0.36 | 0.04 | 0.02 | 8.27 | 8.29 (3.0%) |
| Malaysia (#4) | 4101604630 | 134.6 | 206.2 | 0.60 | 0.40 | 0.40 | 0.02 | 0.01 | 6.87 | 6.89 (5.1%) |
| Malaysia (#5) | 4101165060 | 181.9 | 166.7 | 0.59 | 0.40 | 0.39 | 2.36 | 0.40 | 5.23 | 5.63 (3.1%) |
| Bangladesh (#1) | 4090983870 | 1,405.9 | 353.6 | 0.36 | 0.46 | 0.44 | 6.24 | 0.41 | 10.53 | 10.94 (0.8%) |
| Bangladesh (#2) | 4090988770 | 1,074.5 | 345.4 | 0.35 | 0.46 | 0.44 | 26.99 | 2.53 | 4.43 | 6.96 (0.6%) |
| Bangladesh (#3) | 4090993180 | 531.4 | 297.8 | 0.31 | 0.45 | 0.44 | 11.53 | 2.39 | 4.11 | 6.50 (1.2%) |
| Bangladesh (#4) | 4090994890 | 798.2 | 224.8 | 0.28 | 0.43 | 0.31 | 7.38 | 1.57 | 3.76 | 5.33 (0.7%) |
| Bangladesh (#5) | 4091004220 | 469.5 | 268.2 | 0.28 | 0.46 | 0.40 | 13.59 | 0.32 | 4.73 | 5.05 (1.1%) |

### 4.3 Methodological Calibration Ablation (v1 versus v2)

Comparing the initial v1 pipeline against the refined v2 pipeline (Figure 6) quantifies the importance of physical SAR pairing and monotonic terrain conditioning. Replacing mixed-orbit Otsu segmentation (which clamped at −1.2 dB) with same-orbit dual-VH criteria eliminated widespread dry-land false positives, reducing detected flood area from 407.5/362.1 km² to 4.09/2.52 km² in Malaysia and from 827.0/849.7 km² to 455.3/431.0 km² in Bangladesh while improving Bangladesh flood validation F1 from 0.171 to 0.196 and IoU from 0.094 to 0.109. Simultaneously, replacing flat-valley TWI with slope-gated SPI and percentile rescaling increased Bangladesh Tier A MCI AUC by +0.117 (from 0.568 to 0.685), raised peak Random Forest AUC in both countries (Malaysia 0.794 to 0.856; Bangladesh 0.849 to 0.893), and resolved the degenerate v1 PCHZ zones (0.24–3.13 km² total cascading area; 0.0 km² Class 3) into spatially coherent multi-hazard classes.

[[FIGURE_4]]

## 5. Discussion

### 5.1 Geomorphological, Urban, and Sensor Controls on Cross-Country Divergence

The comparative findings highlight two physical and observational mechanisms that explain why identical open-data workflows perform differently across Malaysia and Bangladesh.

First, the divergence in inventory-free Tier A MCI accuracy (AUC = 0.685 in Bangladesh versus 0.426 in Malaysia) despite comparable Random Forest performance (AUC = 0.856 in Malaysia; 0.854–0.893 in Bangladesh) reflects the interplay between terrain modification and inventory reporting bias. In the rapidly urbanized Klang–Langat corridor, open landslide databases (NASA GLC and GLIDE) predominantly document impactful slope failures on residential and highway cut-slopes along suburban foothill margins characterized by moderate slope and high built-up proximity, whereas failures on uninhabited steep forested ridges of the Titiwangsa Range rarely enter media-derived catalogs. A slope-dominated inventory-free index consequently ranks remote forested peaks highest, yielding low AUC against urban-concentrated open records, while Random Forest captures the foothill cut-slope signature and achieves 5.4× enrichment. In Bangladesh's CHA corridor, Rabby & Li's (2020) systematic field-and-satellite inventory spans rural and peri-urban Tertiary hills where natural topography and hill-cutting align more closely with slope and stream-power proxies.

Second, the contrast in Sentinel-1 flood validation reflects fundamental SAR scattering physics. In Bangladesh's wide alluvial valleys, unobstructed standing water produces specular reflection and clear same-orbit VH backscatter drops, yielding Precision = 0.292 and F1 = 0.196 even against a reference map acquired two weeks earlier that included saturated wet soils. In Hulu Langat, however, the EOS-RS Flood Proxy Map was generated using ARIA interferometric SAR (InSAR) coherence loss from Single Look Complex (SLC) phase data, which detects inundation within built-up neighborhoods and under dense tropical canopy even where amplitude backscatter remains elevated due to urban double-bounce and volume scattering. Because GEE natively archives Sentinel-1 GRD amplitude rather than SLC phase, GRD-only amplitude thresholding captures unobstructed open valley water (2.5–4.1 km²) but exhibits low recall against coherence-derived urban flood footprints. Identifying this sensor boundary provides a concrete operational insight for practitioners deploying GEE in urbanized tropical catchments.

### 5.2 Workflow Transferability Assessment

Synthesizing the 2 × 2 comparative experiment directly addresses RQ3 (Table 8).

**Table 8.** Cross-regional transferability assessment of the six-stage comparative GEE workflow.

| Workflow Stage | Transferability Level | Directly Transferable Components | Components Requiring Local Adjustment | Empirical Evidence |
|---|---|---|---|---|
| Stage 1: Rainfall Conditioning | High (Transferable As-Is) | CHIRPS and GPM IMERG aggregation, 7/14/30-day antecedent windows, normalized rainfall index | Interpretation of convective burst vs. multi-week pre-conditioning; local gauge bias checks | IMERG exceeded CHIRPS by 41.8% in MYS vs. 14.2% in BGD; BGD antecedent load was 3.3× MYS |
| Stage 2: Tier A MCI Susceptibility | Low (Urban Foothills) to Moderate (Rural Hills) | Copernicus DEM derivatives, SPI, Sentinel-2 NDVI, WorldCover extraction | Cannot detect unmapped urban/road cut-slopes; local calibration required where anthropogenic cuts dominate | BGD MCI AUC = 0.685 vs. MYS MCI AUC = 0.426 |
| Stage 2: Tier B RF Susceptibility | High (Architecture); Local (Weights) | Ten-predictor stack, buffered pseudo-absence sampling, 70/30 AUC-ROC protocol | Local model training on regional inventory (even modest sample sizes such as n = 57 suffice) | MYS RF AUC = 0.856; BGD RF AUC = 0.854–0.893; 5.2×–5.4× enrichment |
| Stage 3: Drainage Connectivity | High (Transferable As-Is) | MERIT Hydro HAND, channel distance, Borselli IC formulation, HydroBASINS units | Minor adjustment of stream initiation threshold (0.75 km² steep headwaters vs. 1.5 km² wide valleys) | Consistently distinguished isolated hillslopes (C1) from coupled corridors (C4) |
| Stage 4: Sentinel-1 GRD Flood Extent | Moderate (Open Plains); Low (Urban/Canopy Valleys) | Same-orbit backscatter pairing, JRC permanent water mask, DEM slope mask | Regional backscatter thresholds; urbanized tropical valleys require external SLC InSAR coherence or optical fusion | BGD open-plain F1 = 0.196 (Precision 0.292) vs. MYS urban/canopy F1 = 0.002 against EOS-RS |
| Stage 5: PCHZ Zonation | High (Structural) | Five-class non-causal hierarchy, CHPI structure, capture-enrichment validation | Coupling radius and active susceptibility tier (RF strongly preferred over MCI when inventory exists) | Tuned C3+C4 enrichment reached 5.4× (MYS) and 4.9× (BGD) |

### 5.3 Methodological Limitations and Future Work

Four open-data limitations qualify these findings. First, gridded satellite precipitation products (5.5–11 km) smooth localized storm cores relative to dense rain-gauge networks. Second, Sentinel-1 GRD amplitude cannot replace InSAR coherence for flood detection inside dense urban fabrics, and satellite surface-change anomalies alone never establish landslide occurrence without independent inventories. Third, MERIT Hydro (~90 m) represents natural topography rather than engineered urban stormwater networks and culverts. Fourth, PCHZ Class 3 and Class 4 delineations identify zones of potential hydrological coupling rather than confirmed landslide-dam breach floods.

Future extensions building on this validated open GEE framework should explore explicit drainage-connectivity-aware routing algorithms that trace downslope paths from individual unstable slopes directly into flood polygons, ingestion of externally processed Sentinel-1 SLC coherence maps (e.g., ARIA or ASF HyP3) into GEE for urbanized tropical basins, and uncertainty-weighted multi-hazard indices propagating sensor reliability across precipitation, terrain, and SAR inputs.

## 6. Conclusions

This study developed, calibrated, and empirically evaluated a six-stage comparative Google Earth Engine framework for assessing rainfall-induced landslides and potential cascading floods in Hulu Langat (Malaysia, December 2021) and the Chattogram–Rangamati–Bandarban corridor (Bangladesh, June 2017). Auditing local open datasets recovered 14 misdated June 2017 landslide records in the CHA inventory (confirming 286 event landslides and 70.5% mobile slide and flow failure types) and established Hulu Langat (977 EOS-RS flood polygons) as an appropriate Malaysian comparative testbed.

Results from the 2 × 2 cross-regional transferability experiment show that rainfall conditioning (Stage 1), MERIT Hydro drainage connectivity (Stage 3), the Random Forest susceptibility architecture (Stage 2 Tier B), and the non-causal five-class PCHZ zonation structure (Stage 5) transfer reliably across both monsoon settings, achieving Random Forest holdout AUC values of 0.856 in Malaysia and 0.854–0.893 in Bangladesh with 5.2×–5.4× empirical landslide enrichment in locally tuned hazard zones. Sub-basin hotspot aggregation further differentiates localized foothill-to-valley clustering in Malaysia (top five HydroBASINS L10 sub-basins containing 73.8% of coupled C3+C4 zones) from broader multi-corridor dispersion across southeastern Bangladesh (top five HydroBASINS L9 sub-basins containing 31.0%). Conversely, inventory-free terrain susceptibility (Stage 2 Tier A) degrades in urbanized foothill corridors dominated by engineered cut-slopes, and GEE-native Sentinel-1 GRD amplitude flood mapping (Stage 4) transfers effectively to open alluvial plains in Bangladesh but requires InSAR coherence augmentation in densely urbanized and forested Malaysian valleys. Together, these findings provide an auditable open-data benchmark for comparative cascading-hazard assessment across monsoon Asia.

## Data and Code Availability

All local preprocessing scripts, cleaned validation datasets, GEE upload bundles, figures, exported Stage 6 comparison tables, spatial hazard GeoTIFFs, and reproducible GEE scripts are archived in the project repository: local data audit and GEE upload preparation (`scripts/prepare_local_data.py`, `processed/data_audit_report.md`, `processed/gee_uploads/`); modular and standalone GEE scripts exporting to Google Drive folder `cascading-hazards` (`gee/00_config_study_areas.js` through `gee/07_export_maps_and_hotspots.js`, `gee/run_all_standalone.js`); exported comparison, sub-basin hotspot, daily rainfall CSVs, and v2 spatial hazard GeoTIFFs (`cascading-hazards/Stage6_Transferability_Comparison_MYS_BGD*.csv`, `cascading-hazards/Stage5_SubBasin_Hotspots_v2_*.csv`, `cascading-hazards/Stage1_Daily_Rainfall_*.csv`, `cascading-hazards/Map_PCHZ_RGB_v2_*.tif`, `cascading-hazards/Map_CHPI_RGB_v2_*.tif`); and publication figures and cartographic renderers (`scripts/generate_figures.py`, `scripts/render_spatial_maps.py`, `figures/`, and `figures/individual/`).

## References

- Ahmed, B., Rahman, M. S., Sammonds, P., Islam, R., & Uddin, K. (2020). Application of geospatial technologies in developing a dynamic landslide early warning system in a humanitarian context: The Rohingya refugee crisis in Cox's Bazar, Bangladesh. *Geomatics, Natural Hazards and Risk*, 11(1), 446–468. https://doi.org/10.1080/19475705.2020.1726480
- Alam, A., Ahmed, B., Sammonds, P., & Kamal, A. S. M. M. (2023). Applying rainfall threshold estimates and frequency ratio model for landslide hazard assessment in the coastal mountain setting of South Asia. *Natural Hazards Research*, 3(3), 531–545.
- Borselli, L., Cassi, P., & Torri, D. (2008). Prolegomena to sediment and flow connectivity in the landscape: A GIS and field numerical assessment. *Catena*, 75(3), 268–277. https://doi.org/10.1016/j.catena.2008.07.006
- Cavalli, M., Trevisani, S., Comiti, F., & Marchi, L. (2013). Geomorphometric assessment of spatial sediment connectivity in small Alpine catchments. *Geomorphology*, 188, 31–41. https://doi.org/10.1016/j.geomorph.2012.05.007
- Kirschbaum, D., Stanley, T., & Zhou, Y. (2015). Spatial and temporal analysis of a global landslide catalog. *Geomorphology*, 249, 4–15. https://doi.org/10.1016/j.geomorph.2015.03.016
- Lee, M. L., Ng, K. Y., Huang, Y. F., & Li, W. C. (2014). Rainfall-induced landslides in Hulu Kelang area, Malaysia. *Natural Hazards*, 70, 353–375. https://doi.org/10.1007/s11069-013-0814-8
- Mansor, N. S., et al. (2026). Satellite-based flood mapping and Google Earth Engine workflows in Malaysia. *(Confirm exact article title and DOI prior to journal submission.)*
- Rabby, Y. W., & Li, Y. (2020). Landslide inventory (2001–2017) of Chittagong Hilly Areas, Bangladesh. *Data*, 5(1), 4. https://doi.org/10.3390/data5010004
- Uddin, K., et al. (2025). Rapid flood inundation mapping in Bangladesh using Sentinel-1 and Google Earth Engine. *(Confirm exact journal volume and DOI prior to journal submission.)*
- Yamazaki, D., Ikeshima, D., Sosa, J., Bates, P. D., Allen, G. H., & Pavelsky, T. M. (2019). MERIT Hydro: A high-resolution global hydrography map based on latest topography dataset. *Water Resources Research*, 55(6), 5053–5073. https://doi.org/10.1029/2019WR024873
- Zaręba, N., Putri, P. Z. B., Banasiak, M., Abdul Karim, M. R., Stanoszek, J., Zulmuji, Z. A., Tomiczek, K. M., Mansor, N. S., & Grodzicka, A. (2026). Comparative Google Earth Engine workflows for flood and landslide diagnostics in Lower Silesia, Poland, and Batang Kali, Malaysia. *Journal of Asian Geography*, 5(2), 46–58. https://doi.org/10.36777/jag2026.5.2.5
- Zulmuji, Z. A., & Mansor, N. S. (2025). GIS-based multi-criteria landslide hazard zonation in Cameron Highlands: An AHP approach for disaster resilience. *Journal of Asian Geography*.
