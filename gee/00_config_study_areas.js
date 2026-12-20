/**
 * ============================================================================
 * Stage 0: Shared Study-Area Configuration & Transferability Parameter Registry
 * Comparative GEE Framework: Rainfall-Induced Landslides and Cascading Floods
 * in Malaysia and Bangladesh
 * ============================================================================
 * Usage:
 *   var cfg = require('users/yahuzaabdulrazak/cascading-hazards:gee/00_config_study_areas.js');
 *   var site = cfg.getCase('MYS_HULU_LANGAT_2021'); // or 'BGD_CHA_2017'
 *
 * Design principle (RO3 - Transferability):
 *   Every parameter is tagged as either:
 *     - SHARED (identical across countries by default)
 *     - LOCALLY_TUNED (region-specific physical/sensor adjustment)
 *   Stage 6 runs both DEFAULT and LOCALLY_TUNED presets to quantify sensitivity.
 */

var EXPORT_FOLDER = 'cascading-hazards';

var DATASETS = {
  CHIRPS: 'UCSB-CHG/CHIRPS/DAILY',
  GPM_IMERG: 'NASA/GPM_L3/IMERG_V07',
  DEM: 'COPERNICUS/DEM/GLO30',
  MERIT_HYDRO: 'MERIT/Hydro/v1_0_1',
  HYDROBASINS_L9: 'WWF/HydroSHEDS/v1/Basins/hybas_9',
  HYDROBASINS_L10: 'WWF/HydroSHEDS/v1/Basins/hybas_10',
  S1_GRD: 'COPERNICUS/S1_GRD',
  S2_SR: 'COPERNICUS/S2_SR_HARMONIZED',
  WORLDCOVER: 'ESA/WorldCover/v200',
  JRC_GSW: 'JRC/GSW1_4/GlobalSurfaceWater',
  NASA_GLC: 'projects/sat-io/open-datasets/events/global_landslide_1970-2019'
};

/**
 * Shared baseline parameters used identically in both countries
 * before testing local calibration in Stage 6.
 */
var DEFAULT_PARAMS = {
  analysisScale: 30,                 // metres (harmonized to Copernicus GLO-30)
  // Stage 1: Rainfall
  antecedentWindowsDays: [7, 14, 30],
  climStartYear: 2001,
  climEndYear: 2020,
  // Stage 2: Landslide Susceptibility (Tier A physically monotonic hillslope MCI)
  mciWeights: {
    slope: 0.40,
    spi: 0.15,
    curvature: 0.15,
    ndviInv: 0.15,
    landCover: 0.15
  },
  susceptibilityHighThresh: 0.65,    // normalized [0,1] threshold for high susceptibility
  susceptibilityMinSlopeDeg: 8.0,    // minimum terrain slope (deg) for hillslope instability
  // Stage 3: Drainage Connectivity
  streamUpaThreshKm2: 1.0,           // MERIT Hydro upstream area >= 1 km^2 defines perennial/major channel
  connectivityDistMaxM: 500,         // hillslope-to-channel coupling distance scale (m)
  connectivityHandMaxM: 30,          // height above nearest drainage coupling scale (m)
  connectivityHighThresh: 0.55,      // normalized [0,1] threshold for strong connectivity
  // Stage 4: Sentinel-1 Flood Extent (same-orbit Δσ0 + absolute VH water ceiling)
  s1Polarization: 'VH',              // VH preferred for open floodwater vs. terrain
  s1SpeckleRadiusM: 50,              // focal median smoothing radius (m)
  s1DiffThreshDb: -2.5,              // same-orbit Δσ0 (event - pre) drop threshold (dB)
  s1MaxEventDb: -18.5,               // absolute event VH water ceiling (dB; rejects bright urban false positives)
  useOtsuThreshold: false,           // disabled by default: unimodal dry landscapes clamp Otsu too loosely
  s1MaxSlopeDeg: 6.0,                // slope mask to suppress radar layover/shadow false positives
  jrcPermanentWaterPct: 80,          // JRC GSW occurrence (%) masked as permanent water
  minFloodPatchPx: 8,                // connected-pixel speckle cleanup at 30 m (~0.72 ha)
  // Stage 5: Potential Cascading-Hazard Zonation
  useRfInPchz: false,                // SHARED_DEFAULT uses inventory-free Tier A MCI; LOCALLY_TUNED uses Tier B RF
  chpiWeights: {
    rain: 0.20,
    susceptibility: 0.30,
    connectivity: 0.25,
    floodProximity: 0.25
  },
  directInterfaceDistM: 90,          // Class 3: hillslope-toe interface within 90 m of observed flood
  floodCouplingRadiusM: 1000         // Class 4: valley/channel coupling distance scale (m)
};

/**
 * Case study definitions grounded in empirical screening (processed/study_area_screening.json).
 */
var CASES = {
  MYS_HULU_LANGAT_2021: {
    id: 'MYS_HULU_LANGAT_2021',
    country: 'Malaysia',
    title: 'Hulu Langat / Langat River Basin (Dec 2021 Tropical Depression 29W)',
    // Covers upper Titiwangsa steep slopes (Hulu Langat, Ampang, Semenyih) to Kajang/Langat floodplain
    bbox: [101.65, 2.85, 102.05, 3.30],
    center: [101.83, 3.10, 11],
    hydroBasinLevel: 'hybas_10',
    eventWindow: { start: '2021-12-16', end: '2021-12-23' },
    peakRainDates: { start: '2021-12-17', end: '2021-12-19' },
    preEventS1: { start: '2021-10-01', end: '2021-12-12' },
    eventS1: { start: '2021-12-18', end: '2021-12-24' },
    preEventS2: { start: '2021-06-01', end: '2021-12-10' },
    s1OrbitPass: null,               // auto-includes available Sentinel-1 pass covering 18-24 Dec 2021
    // Optional user-uploaded GEE assets (set after uploading processed/ or data/ files)
    assets: {
      landslideInventory: null,      // Uses NASA_GLC + built-in verified GLIDE event points below
      referenceFloodMap: 'projects/omega-vigil-504106-f4/assets/mys_eos_rs_dec2021_flood_shp'
    },
    // Locally tuned overrides evaluated in Stage 6 (tropical evergreen rainforest + urbanized valley)
    localOverrides: {
      s1DiffThreshDb: -3.0,          // stricter same-orbit drop to suppress urban/canopy speckle
      s1MaxEventDb: -19.5,           // strict specular open-water VH ceiling in urbanized valley
      s1MaxSlopeDeg: 5.0,            // steeper granitic foothills in Titiwangsa range
      streamUpaThreshKm2: 0.75,      // denser tropical headwater stream network
      susceptibilityHighThresh: 0.60,
      useRfInPchz: true              // uses inventory-calibrated Tier B RF (AUC ~0.80) in locally tuned PCHZ
    },
    // Verified historical GLIDE & documented reference sites inside/near Hulu Langat (for screening check)
    referenceLandslidePoints: [
      { name: 'Hulu Langat Orphanage Landslide (GLIDE LS-2011-000055-MYS)', lon: 101.7975, lat: 3.1167, date: '2011-05-21' },
      { name: 'Bukit Antarabangsa Landslide (GLIDE LS-2008-000242-MYS)',    lon: 101.7673, lat: 3.1857, date: '2008-12-06' },
      { name: 'Highland Towers Landslide (GLIDE LS-1993-000004-MYS)',       lon: 101.7717, lat: 3.1967, date: '1993-12-11' }
    ]
  },

  BGD_CHA_2017: {
    id: 'BGD_CHA_2017',
    country: 'Bangladesh',
    title: 'Chattogram–Rangamati–Bandarban CHA Corridor (June 2017 Monsoon Event)',
    // Encompasses Rangamati (160 Jun17 pts), Bandarban (91), Chattogram (28), and Karnaphuli-Halda-Sangu basins
    bbox: [91.55, 21.50, 92.56, 23.15],
    center: [92.12, 22.38, 9],
    hydroBasinLevel: 'hybas_9',
    eventWindow: { start: '2017-06-11', end: '2017-06-18' },
    peakRainDates: { start: '2017-06-12', end: '2017-06-14' },
    preEventS1: { start: '2017-03-01', end: '2017-05-20' },  // Before Cyclone Mora (30 May 2017)
    eventS1: { start: '2017-06-12', end: '2017-06-22' },
    preEventS2: { start: '2017-01-01', end: '2017-05-20' },
    s1OrbitPass: null,               // Combine ascending & descending for full CHA swath coverage
    assets: {
      landslideInventory: 'projects/omega-vigil-504106-f4/assets/bgd_cha_landslides_wgs84_shp',
      eventLandslideInventory: 'projects/omega-vigil-504106-f4/assets/bgd_cha_landslides_jun2017_wgs84_shp',
      referenceFloodMap: 'projects/omega-vigil-504106-f4/assets/bgd_unosat_chittagong_20170530_shp'
    },
    // Locally tuned overrides evaluated in Stage 6 (unconsolidated Tertiary hills + hill-cutting + tidal/alluvial plains)
    localOverrides: {
      s1DiffThreshDb: -2.5,          // open-water contrast in alluvial valleys & Kaptai margins
      s1MaxEventDb: -19.0,           // specular water VH ceiling
      s1MaxSlopeDeg: 6.0,            // low-to-moderate relief folded hillocks bordering floodplains
      streamUpaThreshKm2: 1.5,       // broader braided/alluvial valley floors
      susceptibilityHighThresh: 0.60,
      useRfInPchz: true              // uses inventory-calibrated Tier B RF (AUC ~0.87) in locally tuned PCHZ
    },
    referenceLandslidePoints: []     // Populated from Rabby & Li (2020) asset (730 pts) + NASA_GLC fallback
  },

  BGD_COXS_BAZAR_2017: {
    id: 'BGD_COXS_BAZAR_2017',
    country: 'Bangladesh',
    title: "Cox's Bazar District Sub-Case (Cyclone Mora May–Jun 2017)",
    bbox: [91.84, 20.85, 92.32, 21.80],
    center: [92.08, 21.35, 10],
    hydroBasinLevel: 'hybas_10',
    eventWindow: { start: '2017-05-28', end: '2017-06-03' },
    peakRainDates: { start: '2017-05-29', end: '2017-05-31' },
    preEventS1: { start: '2017-03-01', end: '2017-05-20' },
    eventS1: { start: '2017-05-30', end: '2017-06-05' },
    preEventS2: { start: '2017-01-01', end: '2017-05-20' },
    s1OrbitPass: null,
    assets: {
      landslideInventory: 'projects/omega-vigil-504106-f4/assets/bgd_cha_landslides_wgs84_shp',
      referenceFloodMap: 'projects/omega-vigil-504106-f4/assets/bgd_unosat_coxsbazar_20170601_shp'
    },
    localOverrides: {
      s1DiffThreshDb: -2.2,
      s1MaxSlopeDeg: 8.0,
      streamUpaThreshKm2: 1.0,
      susceptibilityHighThresh: 0.65
    },
    referenceLandslidePoints: []
  }
};

/**
 * Merge DEFAULT_PARAMS with optional case-specific localOverrides.
 * @param {string} caseId - 'MYS_HULU_LANGAT_2021', 'BGD_CHA_2017', or 'BGD_COXS_BAZAR_2017'
 * @param {boolean} useLocalTuning - false = shared baseline; true = apply regional overrides
 */
function getCase(caseId, useLocalTuning) {
  var c = CASES[caseId];
  if (!c) {
    throw new Error('Unknown caseId: ' + caseId + '. Available: ' + Object.keys(CASES).join(', '));
  }
  var aoiRect = ee.Geometry.Rectangle(c.bbox, null, false);
  // Clip study domain to complete HydroBASINS sub-catchments intersecting the screening box
  var hybas = ee.FeatureCollection(
    c.hydroBasinLevel === 'hybas_9' ? DATASETS.HYDROBASINS_L9 : DATASETS.HYDROBASINS_L10
  ).filterBounds(aoiRect);
  var aoiBasin = hybas.geometry().dissolve();

  var params = {};
  Object.keys(DEFAULT_PARAMS).forEach(function(k) { params[k] = DEFAULT_PARAMS[k]; });
  if (useLocalTuning && c.localOverrides) {
    Object.keys(c.localOverrides).forEach(function(k) { params[k] = c.localOverrides[k]; });
  }

  return {
    id: c.id,
    country: c.country,
    title: c.title,
    bbox: c.bbox,
    center: c.center,
    aoiRect: aoiRect,
    aoi: aoiBasin,
    subBasins: hybas,
    eventWindow: c.eventWindow,
    peakRainDates: c.peakRainDates,
    preEventS1: c.preEventS1,
    eventS1: c.eventS1,
    preEventS2: c.preEventS2,
    s1OrbitPass: c.s1OrbitPass,
    assets: c.assets,
    referenceLandslidePoints: c.referenceLandslidePoints,
    params: params,
    useLocalTuning: Boolean(useLocalTuning)
  };
}

/**
 * Min-max percentile normalization to [0, 1] inside an AOI (robust to outliers).
 * Handles both 1-band GEE percentile keys ('p2','p98') and multi-band ('<band>_p2').
 */
function normalizePercentile(img, aoi, scale, pLow, pHigh) {
  pLow = pLow === undefined ? 2 : pLow;
  pHigh = pHigh === undefined ? 98 : pHigh;
  var single = img.select(0);
  var bandName = ee.String(single.bandNames().get(0));
  var stats = single.reduceRegion({
    reducer: ee.Reducer.percentile([pLow, pHigh]),
    geometry: aoi,
    scale: scale || 90,
    maxPixels: 1e9,
    bestEffort: true
  });
  var kLoPlain = ee.String('p').cat(ee.Number(pLow).format('%d'));
  var kHiPlain = ee.String('p').cat(ee.Number(pHigh).format('%d'));
  var kLoBand  = bandName.cat('_').cat(kLoPlain);
  var kHiBand  = bandName.cat('_').cat(kHiPlain);
  var loVal = ee.Algorithms.If(stats.contains(kLoPlain), stats.get(kLoPlain), stats.get(kLoBand, 0));
  var hiVal = ee.Algorithms.If(stats.contains(kHiPlain), stats.get(kHiPlain), stats.get(kHiBand, 1));
  var lo = ee.Number(ee.Algorithms.If(loVal, loVal, 0));
  var hi = ee.Number(ee.Algorithms.If(hiVal, hiVal, 1));
  return single.subtract(lo).divide(hi.subtract(lo).max(1e-6)).clamp(0, 1);
}

/**
 * Load landslide validation points for a case:
 *  - Uses user-uploaded local inventory asset if configured (e.g., Rabby & Li 2020)
 *  - Otherwise falls back to NASA Global Landslide Catalog + verified reference points.
 */
function getLandslidePoints(site) {
  if (site.assets.landslideInventory) {
    return ee.FeatureCollection(site.assets.landslideInventory).filterBounds(site.aoi);
  }
  var nasa = ee.FeatureCollection(DATASETS.NASA_GLC).filterBounds(site.aoi);
  var refs = ee.FeatureCollection(
    site.referenceLandslidePoints.map(function(pt) {
      return ee.Feature(ee.Geometry.Point([pt.lon, pt.lat]), {
        name: pt.name,
        date: pt.date,
        source: 'GLIDE_Reference'
      });
    })
  );
  return nasa.merge(refs);
}

exports.EXPORT_FOLDER = EXPORT_FOLDER;
exports.DATASETS = DATASETS;
exports.DEFAULT_PARAMS = DEFAULT_PARAMS;
exports.CASES = CASES;
exports.getCase = getCase;
exports.normalizePercentile = normalizePercentile;
exports.getLandslidePoints = getLandslidePoints;
