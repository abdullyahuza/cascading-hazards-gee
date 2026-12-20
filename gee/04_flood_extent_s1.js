/**
 * ============================================================================
 * Stage 4: Sentinel-1 SAR Flood Extent Detection & Validation (RO1 / RO2)
 * Detects event-period open floodwater using Copernicus Sentinel-1 IW GRD:
 *   1. Pre-event median baseline vs. event-period minimum backscatter (dB)
 *   2. Focal-median speckle suppression (50 m radius)
 *   3. Backscatter drop Δσ0 = σ0_event - σ0_pre
 *   4. Automatic Otsu thresholding on Δσ0 (bounded to [-4.0, -1.2] dB) OR
 *      explicit fixed threshold (used for Stage 6 sensitivity testing)
 *   5. Masking permanent water (JRC GSW occurrence >= 80%) and steep slopes
 *      (Copernicus DEM slope > maxSlopeDeg) to suppress radar layover/shadow
 *   6. Connected-pixel noise removal
 *   7. Independent accuracy validation (Precision, Recall, F1, IoU, Kappa)
 *      against EOS-RS Dec 2021 FPM (Malaysia) or UNOSAT / BARC (Bangladesh).
 * ============================================================================
 */

var cfg = require('users/yahuzaabdulrazak/cascading-hazards:gee/00_config_study_areas.js');

/**
 * Compute Otsu threshold from a GEE histogram dictionary {histogram, bucketMeans}.
 * Standard two-class between-class variance maximization.
 */
function otsuThreshold(histDict) {
  var counts = ee.Array(ee.Dictionary(histDict).get('histogram'));
  var means = ee.Array(ee.Dictionary(histDict).get('bucketMeans'));
  var size = means.length().get([0]);
  var total = counts.reduce(ee.Reducer.sum(), [0]).get([0]);
  var sum = means.multiply(counts).reduce(ee.Reducer.sum(), [0]).get([0]);
  var mean = sum.divide(total.max(1));

  var indices = ee.List.sequence(1, size.subtract(1).max(1));
  var bss = ee.Array(indices.map(function(i) {
    var aCounts = counts.slice(0, 0, i);
    var aCount = aCounts.reduce(ee.Reducer.sum(), [0]).get([0]);
    var aMeans = means.slice(0, 0, i);
    var aMean = aMeans.multiply(aCounts).reduce(ee.Reducer.sum(), [0]).get([0])
      .divide(aCount.max(1));
    var bCount = total.subtract(aCount);
    var bMean = sum.subtract(aCount.multiply(aMean)).divide(bCount.max(1));
    return aCount.multiply(aMean.subtract(mean).pow(2))
      .add(bCount.multiply(bMean.subtract(mean).pow(2)));
  }));

  var candMeans = means.slice(0, 1);
  return ee.Number(ee.Algorithms.If(
    size.gt(1),
    candMeans.sort(bss).get([-1]),
    means.get([0])
  ));
}

/**
 * Compute binary accuracy metrics (IoU, F1, Precision, Recall, Kappa) between
 * predicted flood mask (0/1) and reference flood polygon/raster mask (0/1).
 */
function validateFloodMask(predMask, refMask, evalDomain, scale) {
  var tpImg = predMask.eq(1).and(refMask.eq(1)).rename('tp');
  var fpImg = predMask.eq(1).and(refMask.eq(0)).rename('fp');
  var fnImg = predMask.eq(0).and(refMask.eq(1)).rename('fn');
  var tnImg = predMask.eq(0).and(refMask.eq(0)).rename('tn');

  var counts = ee.Image.cat([tpImg, fpImg, fnImg, tnImg]).reduceRegion({
    reducer: ee.Reducer.sum(),
    geometry: evalDomain,
    scale: scale,
    maxPixels: 1e9,
    bestEffort: true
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

  return ee.Dictionary({
    tp_px: tp,
    fp_px: fp,
    fn_px: fn,
    tn_px: tn,
    precision: precision,
    recall: recall,
    f1: f1,
    iou: iou,
    kappa: kappa
  });
}

/**
 * Run Stage 4 Sentinel-1 flood extent detection.
 */
function runFloodStage(site) {
  var aoi = site.aoi;
  var p = site.params;
  var pol = p.s1Polarization;

  var s1Base = ee.ImageCollection(cfg.DATASETS.S1_GRD)
    .filterBounds(aoi)
    .filter(ee.Filter.eq('instrumentMode', 'IW'))
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', pol))
    .filter(ee.Filter.eq('resolution_meters', 10));

  if (site.s1OrbitPass) {
    s1Base = s1Base.filter(ee.Filter.eq('orbitProperties_pass', site.s1OrbitPass));
  }

  var preCol = s1Base.filterDate(site.preEventS1.start, site.preEventS1.end).select(pol);
  var evCol = s1Base.filterDate(site.eventS1.start, site.eventS1.end).select(pol);

  // Compute backscatter change strictly within the SAME orbit pass (ASCENDING or DESCENDING)
  // so look-angle differences between opposing orbits never create false-positive flood drops.
  function sameOrbitPair(passName) {
    var pPre = preCol.filter(ee.Filter.eq('orbitProperties_pass', passName));
    var pEv = evCol.filter(ee.Filter.eq('orbitProperties_pass', passName));
    var hasBoth = pPre.size().gt(0).and(pEv.size().gt(0));
    var preMed = pPre.median().focal_median(p.s1SpeckleRadiusM, 'circle', 'meters');
    var evMin = pEv.min().focal_median(p.s1SpeckleRadiusM, 'circle', 'meters');
    var pairImg = ee.Image.cat([
      evMin.subtract(preMed).rename('s1_diff_db'),
      evMin.rename('s1_event_db'),
      preMed.rename('s1_pre_db')
    ]);
    var emptyImg = ee.Image.constant([0, 0, 0])
      .rename(['s1_diff_db', 's1_event_db', 's1_pre_db'])
      .updateMask(ee.Image(0));
    return ee.Image(ee.Algorithms.If(hasBoth, pairImg, emptyImg));
  }

  var orbitMerged = ee.ImageCollection([
    sameOrbitPair('ASCENDING'),
    sameOrbitPair('DESCENDING')
  ]).min().clip(aoi);

  var preImg = orbitMerged.select('s1_pre_db');
  var evImg = orbitMerged.select('s1_event_db');
  var diffDb = orbitMerged.select('s1_diff_db');

  // Terrain slope mask + JRC permanent surface water mask (preserve native 30 m DEM projection)
  var demCol = ee.ImageCollection(cfg.DATASETS.DEM).filterBounds(aoi).select('DEM');
  var dem = demCol.mosaic().setDefaultProjection(demCol.first().projection()).clip(aoi);
  var slopeDeg = ee.Terrain.products(dem).select('slope');
  var flatMask = slopeDeg.lte(p.s1MaxSlopeDeg);

  var jrc = ee.Image(cfg.DATASETS.JRC_GSW).select('occurrence').unmask(0).clip(aoi);
  var nonPermanentWater = jrc.lt(p.jrcPermanentWaterPct);
  var floodableMask = flatMask.and(nonPermanentWater);

  // Threshold selection: physical drop Δσ0 + specular open-water absolute VH ceiling
  var threshDb = ee.Number(p.s1DiffThreshDb);
  if (p.useOtsuThreshold) {
    var hist = diffDb.updateMask(floodableMask).reduceRegion({
      reducer: ee.Reducer.histogram(64, 0.25),
      geometry: aoi,
      scale: 90,
      maxPixels: 1e8,
      bestEffort: true
    }).get('s1_diff_db');
    var rawOtsu = ee.Number(ee.Algorithms.If(hist, otsuThreshold(hist), p.s1DiffThreshDb));
    threshDb = rawOtsu.max(-4.5).min(-2.0);
  }

  var rawFlood = diffDb.lte(threshDb)
    .and(evImg.lte(p.s1MaxEventDb))
    .and(floodableMask);
  var connPx = rawFlood.selfMask().connectedPixelCount(p.minFloodPatchPx + 4, true);
  var floodMask = rawFlood.and(connPx.gte(p.minFloodPatchPx)).unmask(0).clip(aoi)
    .rename('flood_extent_mask');

  // Compute flood area (km^2)
  var floodAreaVal = floodMask.multiply(ee.Image.pixelArea()).divide(1e6).reduceRegion({
    reducer: ee.Reducer.sum(),
    geometry: aoi,
    scale: p.analysisScale,
    maxPixels: 1e9,
    tileScale: 4,
    bestEffort: true
  }).get('flood_extent_mask', 0);
  var floodAreaKm2 = ee.Number(ee.Algorithms.If(floodAreaVal, floodAreaVal, 0));

  // Optional validation against uploaded reference flood polygons (clipped to reference swath bounds)
  var validationMetrics = ee.Dictionary({
    precision: -1,
    recall: -1,
    f1: -1,
    iou: -1,
    kappa: -1
  });
  if (site.assets.referenceFloodMap) {
    var refFC = ee.FeatureCollection(site.assets.referenceFloodMap).filterBounds(aoi);
    var refMask = ee.Image(0).byte().paint(refFC, 1).clip(aoi).rename('ref_flood');
    var evalDomain = aoi.intersection(refFC.geometry().bounds(100), 100);
    validationMetrics = validateFloodMask(floodMask, refMask, evalDomain, p.analysisScale);
  }

  return {
    preImg: preImg,
    evImg: evImg,
    diffDb: diffDb,
    thresholdDb: threshDb,
    floodMask: floodMask,
    floodableMask: floodableMask,
    floodAreaKm2: ee.Number(floodAreaKm2),
    preSceneCount: preCol.size(),
    eventSceneCount: evCol.size(),
    validation: validationMetrics
  };
}

exports.runFloodStage = runFloodStage;
exports.validateFloodMask = validateFloodMask;

// ============================================================================
// Standalone Execution Block
// ============================================================================
var RUN_STANDALONE = false;
if (RUN_STANDALONE) {
  var CASE_ID = 'MYS_HULU_LANGAT_2021';
  var site = cfg.getCase(CASE_ID, false);
  var out = runFloodStage(site);

  Map.setCenter(site.center[0], site.center[1], site.center[2]);
  Map.addLayer(out.diffDb, { min: -5, max: 2, palette: ['#08306b', '#6baed6', '#f7f7f7', '#ef8a62'] },
    'Sentinel-1 Δσ0 (dB)', false);
  Map.addLayer(out.floodMask.selfMask(), { palette: ['#0284c7'] }, 'Detected Flood Extent (S1)');

  print('Stage 4 Sentinel-1 Scenes (Pre / Event):', out.preSceneCount, out.eventSceneCount);
  print('Applied Δσ0 Threshold (dB):', out.thresholdDb);
  print('Detected Flood Extent Area (km^2):', out.floodAreaKm2);
  print('Validation Metrics vs Reference Map:', out.validation);
}
