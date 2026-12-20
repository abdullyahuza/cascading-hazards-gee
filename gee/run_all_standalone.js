/**
 * ============================================================================
 * ALL-IN-ONE STANDALONE GEE SCRIPT (Stages 0–6, Zero require() dependencies)
 * Comparative Google Earth Engine Framework:
 *   Rainfall-Induced Landslides and Cascading Floods in Malaysia & Bangladesh
 *
 * HOW TO RUN:
 *   1. Open https://code.earthengine.google.com and create a blank script.
 *   2. Paste this entire file.
 *   3. (Optional) Paste your uploaded GEE Asset IDs in USER_ASSETS below.
 *   4. Choose RUN_MODE ('COMPARISON_ALL', 'SINGLE_MYS', or 'SINGLE_BGD').
 *   5. Click "Run", then open the Tasks tab to export the CSV tables.
 * ============================================================================
 */

// ----------------------------------------------------------------------------
// 1. USER CONFIGURATION (edit only this block)
// ----------------------------------------------------------------------------
var RUN_MODE = 'COMPARISON_ALL'; // Options: 'COMPARISON_ALL' | 'SINGLE_MYS' | 'SINGLE_BGD'
var USE_LOCAL_TUNING_IN_SINGLE = true; // Used only for SINGLE_MYS / SINGLE_BGD
var EXPORT_FOLDER = 'cascading-hazards'; // Target Google Drive folder for all exports

var USER_ASSETS = {
  // Uploaded GEE Asset IDs (project: omega-vigil-504106-f4):
  bgdLandslideInventory: 'projects/omega-vigil-504106-f4/assets/bgd_cha_landslides_wgs84_shp',
  bgdJun2017Landslides: 'projects/omega-vigil-504106-f4/assets/bgd_cha_landslides_jun2017_wgs84_shp',
  mysFloodReference: 'projects/omega-vigil-504106-f4/assets/mys_eos_rs_dec2021_flood_shp',
  bgdFloodReference: 'projects/omega-vigil-504106-f4/assets/bgd_unosat_chittagong_20170530_shp',
  bgdCoxsBazarFloodReference: 'projects/omega-vigil-504106-f4/assets/bgd_unosat_coxsbazar_20170601_shp'
};

// ----------------------------------------------------------------------------
// 2. STAGE 0: DATASETS, PARAMETERS & STUDY AREAS
// ----------------------------------------------------------------------------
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

var DEFAULT_PARAMS = {
  analysisScale: 30,
  climStartYear: 2001,
  climEndYear: 2020,
  mciWeights: {
    slope: 0.40,
    spi: 0.15,
    curvature: 0.15,
    ndviInv: 0.15,
    landCover: 0.15
  },
  susceptibilityHighThresh: 0.65,
  susceptibilityMinSlopeDeg: 8.0,
  streamUpaThreshKm2: 1.0,
  connectivityDistMaxM: 500,
  connectivityHandMaxM: 30,
  connectivityHighThresh: 0.55,
  s1Polarization: 'VH',
  s1SpeckleRadiusM: 50,
  s1DiffThreshDb: -2.5,
  s1MaxEventDb: -18.5,
  useOtsuThreshold: false,
  s1MaxSlopeDeg: 6.0,
  jrcPermanentWaterPct: 80,
  minFloodPatchPx: 8,
  useRfInPchz: false,
  chpiWeights: {
    rain: 0.20,
    susceptibility: 0.30,
    connectivity: 0.25,
    floodProximity: 0.25
  },
  directInterfaceDistM: 90,
  floodCouplingRadiusM: 1000
};

var CASES = {
  MYS_HULU_LANGAT_2021: {
    id: 'MYS_HULU_LANGAT_2021',
    country: 'Malaysia',
    title: 'Hulu Langat / Langat River Basin (Dec 2021 Tropical Depression 29W)',
    bbox: [101.65, 2.85, 102.05, 3.30],
    center: [101.83, 3.10, 11],
    hydroBasinLevel: 'hybas_10',
    eventWindow: { start: '2021-12-16', end: '2021-12-23' },
    preEventS1: { start: '2021-10-01', end: '2021-12-12' },
    eventS1: { start: '2021-12-18', end: '2021-12-24' },
    preEventS2: { start: '2021-06-01', end: '2021-12-10' },
    s1OrbitPass: null,
    assets: {
      landslideInventory: null,
      referenceFloodMap: USER_ASSETS.mysFloodReference
    },
    localOverrides: {
      s1DiffThreshDb: -3.0,
      s1MaxEventDb: -19.5,
      s1MaxSlopeDeg: 5.0,
      streamUpaThreshKm2: 0.75,
      susceptibilityHighThresh: 0.60,
      useRfInPchz: true
    },
    referenceLandslidePoints: [
      { name: 'Hulu Langat Orphanage Landslide (GLIDE LS-2011-000055-MYS)', lon: 101.7975, lat: 3.1167, date: '2011-05-21' },
      { name: 'Bukit Antarabangsa Landslide (GLIDE LS-2008-000242-MYS)',    lon: 101.7673, lat: 3.1857, date: '2008-12-06' },
      { name: 'Highland Towers Landslide (GLIDE LS-1993-000004-MYS)',       lon: 101.7717, lat: 3.1967, date: '1993-12-11' }
    ]
  },

  BGD_CHA_2017: {
    id: 'BGD_CHA_2017',
    country: 'Bangladesh',
    title: 'Chattogram-Rangamati-Bandarban CHA Corridor (June 2017 Monsoon Event)',
    bbox: [91.55, 21.50, 92.56, 23.15],
    center: [92.12, 22.38, 9],
    hydroBasinLevel: 'hybas_9',
    eventWindow: { start: '2017-06-11', end: '2017-06-18' },
    preEventS1: { start: '2017-03-01', end: '2017-05-20' },
    eventS1: { start: '2017-06-12', end: '2017-06-22' },
    preEventS2: { start: '2017-01-01', end: '2017-05-20' },
    s1OrbitPass: null,
    assets: {
      landslideInventory: USER_ASSETS.bgdLandslideInventory,
      referenceFloodMap: USER_ASSETS.bgdFloodReference
    },
    localOverrides: {
      s1DiffThreshDb: -2.5,
      s1MaxEventDb: -19.0,
      s1MaxSlopeDeg: 6.0,
      streamUpaThreshKm2: 1.5,
      susceptibilityHighThresh: 0.60,
      useRfInPchz: true
    },
    referenceLandslidePoints: []
  }
};

function getCase(caseId, useLocalTuning) {
  var c = CASES[caseId];
  var aoiRect = ee.Geometry.Rectangle(c.bbox, null, false);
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

// ----------------------------------------------------------------------------
// 3. STAGE 1: RAINFALL CONDITIONING
// ----------------------------------------------------------------------------
function runRainfallStage(site) {
  var aoi = site.aoi;
  var evStart = ee.Date(site.eventWindow.start);
  var evEnd = ee.Date(site.eventWindow.end).advance(1, 'day');

  var chirps = ee.ImageCollection(DATASETS.CHIRPS).filterBounds(aoi).select('precipitation');
  var evCol = chirps.filterDate(evStart, evEnd);

  var eventTotalMm = evCol.sum().rename('rain_event_total_mm').clip(aoi);
  var peak24hMm = evCol.max().rename('rain_peak_24h_mm').clip(aoi);

  var nDays = evEnd.difference(evStart, 'day').toInt();
  var roll3List = ee.List.sequence(0, nDays.subtract(3).max(0)).map(function(d) {
    var s = evStart.advance(d, 'day');
    return chirps.filterDate(s, s.advance(3, 'day')).sum();
  });
  var peak72hMm = ee.ImageCollection.fromImages(roll3List).max()
    .rename('rain_peak_72h_mm').clip(aoi);

  var ant7Mm = chirps.filterDate(evStart.advance(-7, 'day'), evStart).sum().rename('rain_ant_7d_mm').clip(aoi);
  var ant14Mm = chirps.filterDate(evStart.advance(-14, 'day'), evStart).sum().rename('rain_ant_14d_mm').clip(aoi);
  var ant30Mm = chirps.filterDate(evStart.advance(-30, 'day'), evStart).sum().rename('rain_ant_30d_mm').clip(aoi);

  var imergCol = ee.ImageCollection(DATASETS.GPM_IMERG)
    .filterBounds(aoi).filterDate(evStart, evEnd).select('precipitation');
  var imergEventTotalMm = imergCol.map(function(img) { return img.multiply(0.5); })
    .sum().rename('imerg_event_total_mm').clip(aoi);

  var rEventN = normalizePercentile(eventTotalMm, aoi, 5000);
  var rPeakN = normalizePercentile(peak24hMm, aoi, 5000);
  var rAnt14N = normalizePercentile(ant14Mm, aoi, 5000);
  var rainIndex = rEventN.multiply(0.45).add(rPeakN.multiply(0.35)).add(rAnt14N.multiply(0.20))
    .clamp(0, 1).rename('rain_conditioning_index');

  var stack = ee.Image.cat([
    eventTotalMm, peak24hMm, peak72hMm, ant7Mm, ant14Mm, ant30Mm, imergEventTotalMm, rainIndex
  ]);

  var stats = stack.reduceRegion({
    reducer: ee.Reducer.mean().combine({
      reducer2: ee.Reducer.percentile([90]), sharedInputs: true
    }).combine({
      reducer2: ee.Reducer.max(), sharedInputs: true
    }),
    geometry: aoi,
    scale: 5000,
    maxPixels: 1e8,
    bestEffort: true
  });

  return {
    stack: stack,
    rainIndex: rainIndex,
    stats: stats,
    dailySeries: chirps.filterDate(evStart.advance(-30, 'day'), evEnd)
  };
}

// ----------------------------------------------------------------------------
// 4. STAGE 2: TWO-TIER LANDSLIDE SUSCEPTIBILITY
// ----------------------------------------------------------------------------
function maskS2SCL(img) {
  var scl = img.select('SCL');
  var clear = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10)).and(scl.neq(11));
  return img.updateMask(clear).divide(10000);
}

function reclassWorldCover(wc) {
  var from = [10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100];
  var to   = [0.35, 0.55, 0.65, 0.70, 0.85, 0.95, 0.10, 0.00, 0.15, 0.10, 0.40];
  return wc.remap(from, to, 0.50).rename('lc_susc_weight');
}

function computeAUC(fc, scoreProp) {
  var thresholds = ee.List.sequence(0, 1, 0.02);
  var positives = fc.filter(ee.Filter.eq('label', 1));
  var negatives = fc.filter(ee.Filter.eq('label', 0));
  var nPos = positives.size().max(1);
  var nNeg = negatives.size().max(1);

  var roc = thresholds.map(function(t) {
    t = ee.Number(t);
    var tpr = positives.filter(ee.Filter.gte(scoreProp, t)).size().divide(nPos);
    var fpr = negatives.filter(ee.Filter.gte(scoreProp, t)).size().divide(nNeg);
    return ee.Feature(null, { threshold: t, tpr: tpr, fpr: fpr });
  });
  var rocFC = ee.FeatureCollection(roc).sort('fpr');
  var fprs = ee.List(rocFC.aggregate_array('fpr'));
  var tprs = ee.List(rocFC.aggregate_array('tpr'));

  var auc = ee.List.sequence(0, fprs.size().subtract(2)).map(function(i) {
    i = ee.Number(i);
    var dx = ee.Number(fprs.get(i.add(1))).subtract(ee.Number(fprs.get(i)));
    var avgY = ee.Number(tprs.get(i.add(1))).add(ee.Number(tprs.get(i))).divide(2);
    return dx.multiply(avgY);
  }).reduce(ee.Reducer.sum());

  return { auc: ee.Number(auc), rocTable: rocFC };
}

function runSusceptibilityStage(site) {
  var aoi = site.aoi;
  var scale = site.params.analysisScale;

  var demCol = ee.ImageCollection(DATASETS.DEM).filterBounds(aoi).select('DEM');
  var dem = demCol.mosaic().setDefaultProjection(demCol.first().projection()).rename('elevation').clip(aoi);
  var terrain = ee.Terrain.products(dem);
  var slopeDeg = terrain.select('slope').rename('slope_deg');
  var aspectDeg = terrain.select('aspect').rename('aspect_deg');
  var laplacian = dem.convolve(ee.Kernel.laplacian8({ normalize: false })).abs().rename('curvature_mag');

  var merit = ee.Image(DATASETS.MERIT_HYDRO).clip(aoi);
  var upaM2 = merit.select('upa').multiply(1e6).max(900);
  var slopeRad = slopeDeg.multiply(Math.PI / 180).max(0.01);
  var twi = upaM2.divide(90).divide(slopeRad.tan()).log().rename('twi');
  var spi = upaM2.divide(90).multiply(slopeRad.tan()).max(1e-3).log().rename('spi');

  var streams = merit.select('upa').gte(site.params.streamUpaThreshKm2).selfMask();
  var distDrainM = streams.fastDistanceTransform(256).sqrt().multiply(90).rename('dist_drainage_m').clip(aoi);

  var s2 = ee.ImageCollection(DATASETS.S2_SR)
    .filterBounds(aoi)
    .filterDate(site.preEventS2.start, site.preEventS2.end)
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 45))
    .map(maskS2SCL).median().clip(aoi);
  var ndvi = s2.normalizedDifference(['B8', 'B4']).rename('ndvi').unmask(0.5);
  var ndmi = s2.normalizedDifference(['B8', 'B11']).rename('ndmi').unmask(0.2);

  var wc = ee.ImageCollection(DATASETS.WORLDCOVER).first().select('Map').clip(aoi);
  var lcWeight = reclassWorldCover(wc);

  var slopeN = slopeDeg.divide(30).clamp(0, 1);
  var slopeGate = slopeDeg.divide(8).clamp(0, 1);
  var spiN = normalizePercentile(spi, aoi, 90);
  var curvN = normalizePercentile(laplacian, aoi, 90);
  var ndviInvN = ee.Image(1).subtract(ndvi.clamp(0, 1));

  var w = site.params.mciWeights;
  var nonWater = wc.neq(80);
  var mciRaw = slopeN.multiply(w.slope)
    .add(spiN.multiply(w.spi))
    .add(curvN.multiply(w.curvature))
    .add(ndviInvN.multiply(w.ndviInv))
    .add(lcWeight.multiply(w.landCover))
    .multiply(slopeGate);

  var mciIndex = normalizePercentile(mciRaw.multiply(nonWater), aoi, 90, 2, 98)
    .multiply(nonWater).clamp(0, 1).rename('ls_susc_mci');

  var highSuscMaskMci = mciIndex.gte(site.params.susceptibilityHighThresh)
    .and(slopeDeg.gte(site.params.susceptibilityMinSlopeDeg)).rename('ls_high_mask_mci');

  var predictors = ee.Image.cat([dem, slopeDeg, aspectDeg, laplacian, twi, spi, distDrainM, ndvi, ndmi, lcWeight]);
  var lsPoints = getLandslidePoints(site);
  var nPos = lsPoints.size();

  var posBuffer = lsPoints.geometry().buffer(500);
  var nonLsDomain = aoi.difference(posBuffer, 100);
  var negPoints = ee.FeatureCollection.randomPoints({
    region: nonLsDomain, points: nPos.max(30), seed: 42
  }).map(function(f) { return f.set('label', 0); });
  var posLabeled = lsPoints.map(function(f) { return f.set('label', 1); });

  var sampled = predictors.addBands(mciIndex).sampleRegions({
    collection: posLabeled.merge(negPoints),
    properties: ['label'],
    scale: scale,
    geometries: false
  }).randomColumn('rand', 42);

  var mciEval = computeAUC(sampled, 'ls_susc_mci');
  var trainSet = sampled.filter(ee.Filter.lt('rand', 0.7));
  var testSet = sampled.filter(ee.Filter.gte('rand', 0.7));

  var rfClassifier = ee.Classifier.smileRandomForest({
    numberOfTrees: 150, minLeafPopulation: 3, seed: 42
  }).setOutputMode('PROBABILITY').train({
    features: trainSet,
    classProperty: 'label',
    inputProperties: predictors.bandNames()
  });

  var rfIndex = predictors.classify(rfClassifier).multiply(nonWater).clamp(0, 1).rename('ls_susc_rf');
  var highSuscMaskRf = rfIndex.gte(site.params.susceptibilityHighThresh)
    .and(slopeDeg.gte(site.params.susceptibilityMinSlopeDeg)).rename('ls_high_mask_rf');
  var rfEval = computeAUC(testSet.classify(rfClassifier, 'ls_susc_rf'), 'ls_susc_rf');

  var activeSusc = site.params.useRfInPchz ? rfIndex : mciIndex;
  var activeHighMask = site.params.useRfInPchz ? highSuscMaskRf : highSuscMaskMci;

  return {
    predictors: predictors,
    mciIndex: mciIndex,
    rfIndex: rfIndex,
    activeIndex: activeSusc,
    highSuscMask: activeHighMask,
    inventoryPoints: lsPoints,
    inventoryCount: nPos,
    mciAUC: mciEval.auc,
    rfAUC: rfEval.auc
  };
}

// ----------------------------------------------------------------------------
// 5. STAGE 3: DRAINAGE CONNECTIVITY
// ----------------------------------------------------------------------------
function runConnectivityStage(site, optionalNdvi) {
  var aoi = site.aoi;
  var merit = ee.Image(DATASETS.MERIT_HYDRO).clip(aoi);
  var upaKm2 = merit.select('upa').max(0.0081);
  var handM = merit.select('hnd').max(0).rename('hand_m');

  var demCol = ee.ImageCollection(DATASETS.DEM).filterBounds(aoi).select('DEM');
  var dem = demCol.mosaic().setDefaultProjection(demCol.first().projection()).clip(aoi);
  var slopeFrac = ee.Terrain.products(dem).select('slope').multiply(Math.PI / 180).tan().clamp(0.005, 1.0);
  var wFactor = optionalNdvi
    ? ee.Image(1.0).subtract(optionalNdvi.clamp(0, 0.9).multiply(0.85)).clamp(0.15, 1.0)
    : ee.Image.constant(0.5);

  var channelMask = upaKm2.gte(site.params.streamUpaThreshKm2).rename('drainage_channel');
  var distChannelM = channelMask.selfMask().fastDistanceTransform(256).sqrt().multiply(90)
    .rename('dist_channel_m').clip(aoi);

  var dUp = wFactor.multiply(slopeFrac).multiply(upaKm2.multiply(1e6).sqrt());
  var dDn = distChannelM.max(30).divide(wFactor.multiply(slopeFrac));
  var icRaw = dUp.divide(dDn.max(1e-3)).log10().rename('connectivity_ic_raw');

  var proxChannel = distChannelM.multiply(-1).divide(site.params.connectivityDistMaxM).exp();
  var handCoupling = handM.multiply(-1).divide(site.params.connectivityHandMaxM).exp();
  var icNorm = normalizePercentile(icRaw, aoi, 90);

  var connIndex = icNorm.multiply(0.45).add(proxChannel.multiply(0.35)).add(handCoupling.multiply(0.20))
    .clamp(0, 1).rename('drainage_connectivity_index');
  var highConnMask = connIndex.gte(site.params.connectivityHighThresh).rename('high_connectivity_mask');

  return {
    channelMask: channelMask,
    distChannelM: distChannelM,
    handM: handM,
    icRaw: icRaw,
    connIndex: connIndex,
    highConnMask: highConnMask
  };
}

// ----------------------------------------------------------------------------
// 6. STAGE 4: SENTINEL-1 FLOOD EXTENT & VALIDATION
// ----------------------------------------------------------------------------
function otsuThreshold(histDict) {
  var counts = ee.Array(ee.Dictionary(histDict).get('histogram'));
  var means = ee.Array(ee.Dictionary(histDict).get('bucketMeans'));
  var size = means.length().get([0]);
  var total = counts.reduce(ee.Reducer.sum(), [0]).get([0]);
  var sum = means.multiply(counts).reduce(ee.Reducer.sum(), [0]).get([0]);
  var mean = sum.divide(total.max(1));

  var bss = ee.Array(ee.List.sequence(1, size.subtract(1).max(1)).map(function(i) {
    var aCounts = counts.slice(0, 0, i);
    var aCount = aCounts.reduce(ee.Reducer.sum(), [0]).get([0]);
    var aMeans = means.slice(0, 0, i);
    var aMean = aMeans.multiply(aCounts).reduce(ee.Reducer.sum(), [0]).get([0]).divide(aCount.max(1));
    var bCount = total.subtract(aCount);
    var bMean = sum.subtract(aCount.multiply(aMean)).divide(bCount.max(1));
    return aCount.multiply(aMean.subtract(mean).pow(2)).add(bCount.multiply(bMean.subtract(mean).pow(2)));
  }));

  var candMeans = means.slice(0, 1);
  return ee.Number(ee.Algorithms.If(
    size.gt(1),
    candMeans.sort(bss).get([-1]),
    means.get([0])
  ));
}

function validateFloodMask(predMask, refMask, evalDomain, scale) {
  var counts = ee.Image.cat([
    predMask.eq(1).and(refMask.eq(1)).rename('tp'),
    predMask.eq(1).and(refMask.eq(0)).rename('fp'),
    predMask.eq(0).and(refMask.eq(1)).rename('fn'),
    predMask.eq(0).and(refMask.eq(0)).rename('tn')
  ]).reduceRegion({
    reducer: ee.Reducer.sum(), geometry: evalDomain, scale: scale, maxPixels: 1e9, bestEffort: true
  });
  var tp = ee.Number(counts.get('tp'));
  var fp = ee.Number(counts.get('fp'));
  var fn = ee.Number(counts.get('fn'));
  var tn = ee.Number(counts.get('tn'));
  var n = tp.add(fp).add(fn).add(tn).max(1);
  var precision = tp.divide(tp.add(fp).max(1));
  var recall = tp.divide(tp.add(fn).max(1));
  var f1 = precision.multiply(recall).multiply(2).divide(precision.add(recall).max(1e-6));
  var iou = tp.divide(tp.add(fp).add(fn).max(1));
  var po = tp.add(tn).divide(n);
  var pe = tp.add(fp).multiply(tp.add(fn)).add(fn.add(tn).multiply(fp.add(tn))).divide(n.pow(2));
  var kappa = po.subtract(pe).divide(ee.Number(1).subtract(pe).max(1e-6));
  return ee.Dictionary({ precision: precision, recall: recall, f1: f1, iou: iou, kappa: kappa });
}

function runFloodStage(site) {
  var aoi = site.aoi;
  var p = site.params;
  var pol = p.s1Polarization;

  var s1Base = ee.ImageCollection(DATASETS.S1_GRD)
    .filterBounds(aoi)
    .filter(ee.Filter.eq('instrumentMode', 'IW'))
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', pol))
    .filter(ee.Filter.eq('resolution_meters', 10));

  if (site.s1OrbitPass) {
    s1Base = s1Base.filter(ee.Filter.eq('orbitProperties_pass', site.s1OrbitPass));
  }

  var preCol = s1Base.filterDate(site.preEventS1.start, site.preEventS1.end).select(pol);
  var evCol = s1Base.filterDate(site.eventS1.start, site.eventS1.end).select(pol);

  function sameOrbitPair(passName) {
    var pPre = preCol.filter(ee.Filter.eq('orbitProperties_pass', passName));
    var pEv = evCol.filter(ee.Filter.eq('orbitProperties_pass', passName));
    var hasBoth = pPre.size().gt(0).and(pEv.size().gt(0));
    var preMed = pPre.median().focal_median(p.s1SpeckleRadiusM, 'circle', 'meters');
    var evMin = pEv.min().focal_median(p.s1SpeckleRadiusM, 'circle', 'meters');
    var pairImg = ee.Image.cat([
      evMin.subtract(preMed).rename('s1_diff_db'),
      evMin.rename('s1_event_db')
    ]);
    var emptyImg = ee.Image.constant([0, 0])
      .rename(['s1_diff_db', 's1_event_db']).updateMask(ee.Image(0));
    return ee.Image(ee.Algorithms.If(hasBoth, pairImg, emptyImg));
  }

  var orbitMerged = ee.ImageCollection([
    sameOrbitPair('ASCENDING'),
    sameOrbitPair('DESCENDING')
  ]).min().clip(aoi);

  var evImg = orbitMerged.select('s1_event_db');
  var diffDb = orbitMerged.select('s1_diff_db');

  var demCol = ee.ImageCollection(DATASETS.DEM).filterBounds(aoi).select('DEM');
  var dem = demCol.mosaic().setDefaultProjection(demCol.first().projection()).clip(aoi);
  var flatMask = ee.Terrain.products(dem).select('slope').lte(p.s1MaxSlopeDeg);
  var nonPermanentWater = ee.Image(DATASETS.JRC_GSW).select('occurrence').unmask(0).clip(aoi).lt(p.jrcPermanentWaterPct);
  var floodableMask = flatMask.and(nonPermanentWater);

  var threshDb = ee.Number(p.s1DiffThreshDb);
  if (p.useOtsuThreshold) {
    var hist = diffDb.updateMask(floodableMask).reduceRegion({
      reducer: ee.Reducer.histogram(64, 0.25), geometry: aoi, scale: 90, maxPixels: 1e8, bestEffort: true
    }).get('s1_diff_db');
    var rawOtsu = ee.Number(ee.Algorithms.If(hist, otsuThreshold(hist), p.s1DiffThreshDb));
    threshDb = rawOtsu.max(-4.5).min(-2.0);
  }

  var rawFlood = diffDb.lte(threshDb).and(evImg.lte(p.s1MaxEventDb)).and(floodableMask);
  var connPx = rawFlood.selfMask().connectedPixelCount(p.minFloodPatchPx + 4, true);
  var floodMask = rawFlood.and(connPx.gte(p.minFloodPatchPx)).unmask(0).clip(aoi).rename('flood_extent_mask');

  var floodAreaVal = floodMask.multiply(ee.Image.pixelArea()).divide(1e6).reduceRegion({
    reducer: ee.Reducer.sum(), geometry: aoi, scale: p.analysisScale, maxPixels: 1e9, tileScale: 4, bestEffort: true
  }).get('flood_extent_mask', 0);
  var floodAreaKm2 = ee.Number(ee.Algorithms.If(floodAreaVal, floodAreaVal, 0));

  var validationMetrics = ee.Dictionary({ iou: -1, f1: -1, precision: -1, recall: -1, kappa: -1 });
  if (site.assets.referenceFloodMap) {
    var refFC = ee.FeatureCollection(site.assets.referenceFloodMap).filterBounds(aoi);
    var refMask = ee.Image(0).byte().paint(refFC, 1).clip(aoi).rename('ref_flood');
    var evalDomain = aoi.intersection(refFC.geometry().bounds(100), 100);
    validationMetrics = validateFloodMask(floodMask, refMask, evalDomain, p.analysisScale);
  }

  return {
    diffDb: diffDb,
    thresholdDb: threshDb,
    floodMask: floodMask,
    floodAreaKm2: ee.Number(floodAreaKm2),
    preSceneCount: preCol.size(),
    eventSceneCount: evCol.size(),
    validation: validationMetrics
  };
}

// ----------------------------------------------------------------------------
// 7. STAGE 5: POTENTIAL CASCADING-HAZARD ZONATION (PCHZ)
// ----------------------------------------------------------------------------
function runCascadingStage(site) {
  var aoi = site.aoi;
  var p = site.params;

  var rain  = runRainfallStage(site);
  var susc  = runSusceptibilityStage(site);
  var conn  = runConnectivityStage(site, susc.predictors.select('ndvi'));
  var flood = runFloodStage(site);

  var lsIndex = susc.activeIndex;
  var lsHigh = susc.highSuscMask;
  var connIndex = conn.connIndex;
  var connHigh = conn.highConnMask;
  var floodMask = flood.floodMask;

  var distFloodM = floodMask.selfMask().fastDistanceTransform(256).sqrt().multiply(p.analysisScale).clip(aoi);
  var floodProx = distFloodM.multiply(-1).divide(p.floodCouplingRadiusM).exp().unmask(0);

  var floodBasinStats = floodMask.reduceRegions({
    collection: site.subBasins, reducer: ee.Reducer.sum(), scale: p.analysisScale
  });
  var floodedBasins = floodBasinStats.filter(ee.Filter.gt('sum', 10));
  var inFloodedBasin = ee.Image(0).byte().paint(floodedBasins, 1).clip(aoi);

  var w = p.chpiWeights;
  var chpi = rain.rainIndex.multiply(w.rain)
    .add(lsIndex.multiply(w.susceptibility))
    .add(connIndex.multiply(w.connectivity))
    .add(floodProx.multiply(w.floodProximity))
    .clamp(0, 1).rename('chpi_index');

  var atFloodInterface = distFloodM.lte(p.directInterfaceDistM).unmask(0);
  var nearFlood = distFloodM.lte(p.floodCouplingRadiusM).unmask(0);
  var directOverlap = lsHigh.and(floodMask.eq(1).or(atFloodInterface));
  var coupledCascading = lsHigh.and(connHigh).and(nearFlood.or(inFloodedBasin.eq(1))).and(directOverlap.not());

  var pchz = ee.Image(0).byte()
    .where(lsHigh, 1)
    .where(floodMask.eq(1), 2)
    .where(directOverlap, 3)
    .where(coupledCascading, 4)
    .clip(aoi).rename('pchz_class');

  var lsSampledPchz = pchz.sampleRegions({
    collection: susc.inventoryPoints, scale: p.analysisScale, geometries: false
  });
  var lsTotal = lsSampledPchz.size().max(1);
  var lsInHazardPct = lsSampledPchz.filter(ee.Filter.inList('pchz_class', [1, 3, 4]))
    .size().divide(lsTotal).multiply(100);
  var lsInCoupledPct = lsSampledPchz.filter(ee.Filter.inList('pchz_class', [3, 4]))
    .size().divide(lsTotal).multiply(100);

  var pixelAreaKm2 = ee.Image.pixelArea().divide(1e6);
  var classAreas = ee.Dictionary.fromLists(
    ['class0_low_km2', 'class1_isolated_ls_km2', 'class2_isolated_flood_km2',
     'class3_direct_overlap_km2', 'class4_coupled_cascading_km2'],
    [0, 1, 2, 3, 4].map(function(cls) {
      var areaVal = pchz.eq(cls).multiply(pixelAreaKm2).reduceRegion({
        reducer: ee.Reducer.sum(), geometry: aoi, scale: p.analysisScale, maxPixels: 1e9, tileScale: 4, bestEffort: true
      }).get('pchz_class', 0);
      return ee.Algorithms.If(areaVal, areaVal, 0);
    })
  );

  var basinSummary = ee.Image.cat([
    chpi,
    rain.stack.select('rain_event_total_mm'),
    lsIndex,
    connIndex,
    pchz.eq(1).multiply(pixelAreaKm2).rename('isolated_ls_km2'),
    pchz.eq(2).multiply(pixelAreaKm2).rename('isolated_flood_km2'),
    pchz.eq(3).multiply(pixelAreaKm2).rename('direct_overlap_km2'),
    pchz.eq(4).multiply(pixelAreaKm2).rename('coupled_cascading_km2')
  ]).reduceRegions({
    collection: site.subBasins.select(['HYBAS_ID', 'NEXT_DOWN', 'SUB_AREA', 'UP_AREA']),
    reducer: ee.Reducer.mean().combine({ reducer2: ee.Reducer.sum(), sharedInputs: true }),
    scale: 90
  });

  return {
    rain: rain, susc: susc, conn: conn, flood: flood,
    chpi: chpi, pchz: pchz, classAreas: classAreas,
    lsInHazardPct: lsInHazardPct, lsInCoupledPct: lsInCoupledPct,
    basinSummary: basinSummary
  };
}

// ----------------------------------------------------------------------------
// 8. STAGE 6: EXECUTION & EXPORTS
// ----------------------------------------------------------------------------
var pchzVis = {
  min: 0, max: 4,
  palette: ['#f1f5f9', '#f59e0b', '#3b82f6', '#9333ea', '#dc2626']
};

function evaluateRun(caseId, useLocalTuning) {
  var site = getCase(caseId, useLocalTuning);
  var res = runCascadingStage(site);
  var aoiAreaKm2 = site.aoi.area(100).divide(1e6);
  var cAreas = res.classAreas;
  var rainStats = res.rain.stats;

  return ee.Feature(null, ee.Dictionary({
    case_id: caseId,
    country: site.country,
    mode: useLocalTuning ? 'LOCALLY_TUNED' : 'SHARED_DEFAULT',
    aoi_area_km2: aoiAreaKm2,
    rain_event_mean_mm: rainStats.get('rain_event_total_mm_mean', -1),
    rain_event_p90_mm: rainStats.get('rain_event_total_mm_p90', -1),
    rain_peak24h_max_mm: rainStats.get('rain_peak_24h_mm_max', -1),
    rain_ant14d_mean_mm: rainStats.get('rain_ant_14d_mm_mean', -1),
    imerg_event_mean_mm: rainStats.get('imerg_event_total_mm_mean', -1),
    inventory_points: res.susc.inventoryCount,
    mci_auc_roc: res.susc.mciAUC,
    rf_auc_roc: res.susc.rfAUC,
    s1_pre_scenes: res.flood.preSceneCount,
    s1_event_scenes: res.flood.eventSceneCount,
    s1_thresh_db: res.flood.thresholdDb,
    s1_flood_area_km2: res.flood.floodAreaKm2,
    flood_val_precision: res.flood.validation.get('precision', -1),
    flood_val_recall: res.flood.validation.get('recall', -1),
    flood_val_f1: res.flood.validation.get('f1', -1),
    flood_val_iou: res.flood.validation.get('iou', -1),
    flood_val_kappa: res.flood.validation.get('kappa', -1),
    pchz_c0_low_km2: cAreas.get('class0_low_km2', 0),
    pchz_c1_isolated_ls_km2: cAreas.get('class1_isolated_ls_km2', 0),
    pchz_c2_isolated_flood_km2: cAreas.get('class2_isolated_flood_km2', 0),
    pchz_c3_direct_overlap_km2: cAreas.get('class3_direct_overlap_km2', 0),
    pchz_c4_coupled_cascading_km2: cAreas.get('class4_coupled_cascading_km2', 0),
    ls_captured_in_c1_c3_c4_pct: res.lsInHazardPct,
    ls_captured_in_c3_c4_pct: res.lsInCoupledPct
  }));
}

if (RUN_MODE === 'COMPARISON_ALL') {
  var comparisonTable = ee.FeatureCollection([
    evaluateRun('MYS_HULU_LANGAT_2021', false),
    evaluateRun('MYS_HULU_LANGAT_2021', true),
    evaluateRun('BGD_CHA_2017', false),
    evaluateRun('BGD_CHA_2017', true)
  ]);

  print('=== Stage 6 Comparative Transferability Table v2 (MYS vs. BGD) ===');
  print(comparisonTable);

  Export.table.toDrive({
    collection: comparisonTable,
    description: 'Stage6_Transferability_Comparison_MYS_BGD_v2',
    folder: EXPORT_FOLDER,
    fileFormat: 'CSV'
  });

  var mysPreview = runCascadingStage(getCase('MYS_HULU_LANGAT_2021', true));
  var bgdPreview = runCascadingStage(getCase('BGD_CHA_2017', true));

  Map.setCenter(101.83, 3.10, 10);
  Map.addLayer(mysPreview.pchz, pchzVis, 'Malaysia (Hulu Langat) PCHZ');
  Map.addLayer(mysPreview.flood.floodMask.selfMask(), { palette: ['#0284c7'] }, 'Malaysia S1 Flood Extent', false);
  Map.addLayer(bgdPreview.pchz, pchzVis, 'Bangladesh (CHA) PCHZ', false);
  Map.addLayer(bgdPreview.flood.floodMask.selfMask(), { palette: ['#0284c7'] }, 'Bangladesh S1 Flood Extent', false);

} else {
  var caseId = RUN_MODE === 'SINGLE_MYS' ? 'MYS_HULU_LANGAT_2021' : 'BGD_CHA_2017';
  var site = getCase(caseId, USE_LOCAL_TUNING_IN_SINGLE);
  var res = runCascadingStage(site);

  Map.setCenter(site.center[0], site.center[1], site.center[2]);
  Map.addLayer(res.rain.stack.select('rain_event_total_mm'),
    { min: 50, max: 450, palette: ['#f7fbff', '#6baed6', '#2171b5', '#08306b'] },
    'Stage 1: Event Rainfall (CHIRPS mm)', false);
  Map.addLayer(res.susc.mciIndex,
    { min: 0.15, max: 0.85, palette: ['#1a9850', '#a6d96a', '#ffffbf', '#fdae61', '#d73027'] },
    'Stage 2: MCI Landslide Susceptibility', false);
  Map.addLayer(res.conn.connIndex,
    { min: 0.1, max: 0.9, palette: ['#f7fcf5', '#74c476', '#238b45', '#00441b'] },
    'Stage 3: Drainage Connectivity Index', false);
  Map.addLayer(res.flood.floodMask.selfMask(),
    { palette: ['#0284c7'] }, 'Stage 4: Sentinel-1 Flood Extent', false);
  Map.addLayer(res.pchz, pchzVis, 'Stage 5: PCHZ 5-Class Zonation');

  print('=== Detailed Summary: ' + site.title + ' ===');
  print('Stage 1 Rainfall Stats:', res.rain.stats);
  print('Stage 2 Inventory / MCI AUC / RF AUC:', res.susc.inventoryCount, res.susc.mciAUC, res.susc.rfAUC);
  print('Stage 4 S1 Threshold (dB) / Flood Area (km2):', res.flood.thresholdDb, res.flood.floodAreaKm2);
  print('Stage 4 Validation vs Reference:', res.flood.validation);
  print('Stage 5 PCHZ Areas (km2):', res.classAreas);

  print(ui.Chart.image.series({
    imageCollection: res.rain.dailySeries,
    region: site.aoi,
    reducer: ee.Reducer.mean(),
    scale: 5000
  }).setOptions({
    title: 'Daily Basin-Mean CHIRPS Rainfall: ' + site.title,
    hAxis: { title: 'Date' },
    vAxis: { title: 'Rainfall (mm/day)' }
  }));

  Export.table.toDrive({
    collection: res.basinSummary,
    description: 'Stage5_SubBasin_Hotspots_' + caseId,
    folder: EXPORT_FOLDER,
    fileFormat: 'CSV'
  });
}
