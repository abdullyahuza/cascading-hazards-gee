/**
 * ============================================================================
 * Stage 2: Slope and Environmental Landslide Susceptibility (RO1)
 * Implements a comparative two-tier susceptibility assessment:
 *   Tier A (Transferable Open-Data Baseline): Physics-informed Multi-Criteria
 *           Index (MCI) combining Slope, Elevation, TWI, Curvature, pre-event
 *           Sentinel-2 NDVI, Distance to Drainage, and ESA WorldCover.
 *           Requires NO local landslide inventory to run identically across
 *           Malaysia and Bangladesh (critical for RO3 transferability).
 *   Tier B (Inventory-Calibrated Random Forest): Trained when sufficient
 *           landslide points exist (e.g., Rabby & Li 2020 in Bangladesh or
 *           local/NASA inventory in Malaysia), with 70/30 ROC-AUC validation.
 * ============================================================================
 */

var cfg = require('users/yahuzaabdulrazak/cascading-hazards:gee/00_config_study_areas.js');

/**
 * Cloud-mask Sentinel-2 Surface Reflectance using Scene Classification Layer (SCL).
 */
function maskS2SCL(img) {
  var scl = img.select('SCL');
  // Keep vegetation (4), bare soil (5), water (6), unclassified (7)
  var clear = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10)).and(scl.neq(11));
  return img.updateMask(clear).divide(10000);
}

/**
 * Reclassify ESA WorldCover v200 into ordinal slope-disturbance susceptibility [0, 1].
 * Bare/sparse & built-up hillslope cuts score highest; dense intact forest scores lower.
 */
function reclassWorldCover(wc) {
  var from = [10, 20, 30, 40, 50, 60, 70, 80, 90, 95, 100];
  var to   = [0.35, 0.55, 0.65, 0.70, 0.85, 0.95, 0.10, 0.00, 0.15, 0.10, 0.40];
  return wc.remap(from, to, 0.50).rename('lc_susc_weight');
}

/**
 * Compute Mann-Whitney / trapezoidal AUC-ROC from a FeatureCollection with
 * properties 'label' (0/1) and 'score' ([0,1]).
 */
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

/**
 * Build conditioning factors and Tier A / Tier B landslide susceptibility layers.
 */
function runSusceptibilityStage(site) {
  var aoi = site.aoi;
  var scale = site.params.analysisScale;

  // 1. Terrain derivatives from Copernicus GLO-30 DEM (preserve native 30 m projection before slope)
  var demCol = ee.ImageCollection(cfg.DATASETS.DEM)
    .filterBounds(aoi)
    .select('DEM');
  var dem = demCol.mosaic()
    .setDefaultProjection(demCol.first().projection())
    .rename('elevation')
    .clip(aoi);
  var terrain = ee.Terrain.products(dem);
  var slopeDeg = terrain.select('slope').rename('slope_deg');
  var aspectDeg = terrain.select('aspect').rename('aspect_deg');

  // Plan/profile curvature proxy via Laplacian (3x3 kernel)
  var laplacian = dem.convolve(ee.Kernel.laplacian8({ normalize: false }))
    .abs().rename('curvature_mag');

  // Topographic Wetness Index (TWI) & Stream Power Index (SPI = ln(a * tan(beta)))
  var merit = ee.Image(cfg.DATASETS.MERIT_HYDRO).clip(aoi);
  var upaM2 = merit.select('upa').multiply(1e6).max(900); // km^2 -> m^2
  var slopeRad = slopeDeg.multiply(Math.PI / 180).max(0.01);
  var twi = upaM2.divide(90).divide(slopeRad.tan()).log().rename('twi');
  var spi = upaM2.divide(90).multiply(slopeRad.tan()).max(1e-3).log().rename('spi');

  // Distance to perennial drainage channels (upa >= threshold)
  var streams = merit.select('upa').gte(site.params.streamUpaThreshKm2).selfMask();
  var distDrainM = streams.fastDistanceTransform(256).sqrt().multiply(90)
    .rename('dist_drainage_m').clip(aoi);

  // 2. Pre-event Sentinel-2 vegetation & moisture indices (NDVI, NDMI)
  var s2 = ee.ImageCollection(cfg.DATASETS.S2_SR)
    .filterBounds(aoi)
    .filterDate(site.preEventS2.start, site.preEventS2.end)
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 45))
    .map(maskS2SCL)
    .median()
    .clip(aoi);
  var ndvi = s2.normalizedDifference(['B8', 'B4']).rename('ndvi').unmask(0.5);
  var ndmi = s2.normalizedDifference(['B8', 'B11']).rename('ndmi').unmask(0.2);

  // 3. ESA WorldCover land-cover susceptibility weight
  var wc = ee.ImageCollection(cfg.DATASETS.WORLDCOVER).first().select('Map').clip(aoi);
  var lcWeight = reclassWorldCover(wc);

  // 4. Normalize physically monotonic hillslope factors to [0, 1] for Tier A MCI
  //    Soft slope ramp suppresses flat alluvial plains (slope < 8 deg) so valley floors never score high
  var slopeN = slopeDeg.divide(30).clamp(0, 1).rename('slope_norm');
  var slopeGate = slopeDeg.divide(8).clamp(0, 1);
  var spiN = cfg.normalizePercentile(spi, aoi, 90).rename('spi_norm');
  var curvN = cfg.normalizePercentile(laplacian, aoi, 90).rename('curv_norm');
  var ndviInvN = ee.Image(1).subtract(ndvi.clamp(0, 1)).rename('ndvi_inv_norm');

  var w = site.params.mciWeights;
  var mciRaw = slopeN.multiply(w.slope)
    .add(spiN.multiply(w.spi))
    .add(curvN.multiply(w.curvature))
    .add(ndviInvN.multiply(w.ndviInv))
    .add(lcWeight.multiply(w.landCover))
    .multiply(slopeGate);

  // Mask permanent water and rescale full dynamic range to [0, 1]
  var nonWater = wc.neq(80);
  var mciIndex = cfg.normalizePercentile(mciRaw.multiply(nonWater), aoi, 90, 2, 98)
    .multiply(nonWater).clamp(0, 1).rename('ls_susc_mci');
  var highSuscMaskMci = mciIndex.gte(site.params.susceptibilityHighThresh)
    .and(slopeDeg.gte(site.params.susceptibilityMinSlopeDeg))
    .rename('ls_high_mask_mci');

  var predictors = ee.Image.cat([
    dem, slopeDeg, aspectDeg, laplacian, twi, spi, distDrainM, ndvi, ndmi, lcWeight
  ]);

  // 5. Tier B: Inventory-Calibrated Random Forest Susceptibility
  var lsPoints = cfg.getLandslidePoints(site);
  var nPos = lsPoints.size();

  // Sample terrain-stratified pseudo-absences away from known landslides (buffer 500 m)
  var posBuffer = lsPoints.geometry().buffer(500);
  var nonLsDomain = aoi.difference(posBuffer, 100);
  var negPoints = ee.FeatureCollection.randomPoints({
    region: nonLsDomain,
    points: nPos.max(30),
    seed: 42
  }).map(function(f) { return f.set('label', 0); });
  var posLabeled = lsPoints.map(function(f) { return f.set('label', 1); });
  var allSamples = posLabeled.merge(negPoints);

  var sampled = predictors.addBands(mciIndex).sampleRegions({
    collection: allSamples,
    properties: ['label'],
    scale: scale,
    geometries: false
  }).randomColumn('rand', 42);

  // Evaluate Tier A MCI directly against all inventory + pseudo-absence samples
  var mciEval = computeAUC(sampled, 'ls_susc_mci');

  // Train Tier B Random Forest on 70% split, validate on 30% holdout
  var trainSet = sampled.filter(ee.Filter.lt('rand', 0.7));
  var testSet = sampled.filter(ee.Filter.gte('rand', 0.7));
  var bandNames = predictors.bandNames();

  var rfClassifier = ee.Classifier.smileRandomForest({
    numberOfTrees: 150,
    minLeafPopulation: 3,
    seed: 42
  }).setOutputMode('PROBABILITY').train({
    features: trainSet,
    classProperty: 'label',
    inputProperties: bandNames
  });

  var rfIndex = predictors.classify(rfClassifier)
    .multiply(nonWater).clamp(0, 1).rename('ls_susc_rf');
  var highSuscMaskRf = rfIndex.gte(site.params.susceptibilityHighThresh)
    .and(slopeDeg.gte(site.params.susceptibilityMinSlopeDeg))
    .rename('ls_high_mask_rf');
  var rfTestPred = testSet.classify(rfClassifier, 'ls_susc_rf');
  var rfEval = computeAUC(rfTestPred, 'ls_susc_rf');

  var activeSusc = site.params.useRfInPchz ? rfIndex : mciIndex;
  var activeHighMask = site.params.useRfInPchz ? highSuscMaskRf : highSuscMaskMci;

  return {
    predictors: predictors,
    mciIndex: mciIndex,
    rfIndex: rfIndex,
    activeIndex: activeSusc,
    highSuscMask: activeHighMask,
    highSuscMaskMci: highSuscMaskMci,
    highSuscMaskRf: highSuscMaskRf,
    inventoryPoints: lsPoints,
    inventoryCount: nPos,
    mciAUC: mciEval.auc,
    rfAUC: rfEval.auc,
    rfImportance: rfClassifier.explain().get('importance')
  };
}

exports.runSusceptibilityStage = runSusceptibilityStage;

// ============================================================================
// Standalone Execution Block
// ============================================================================
var RUN_STANDALONE = false;
if (RUN_STANDALONE) {
  var CASE_ID = 'BGD_CHA_2017';
  var site = cfg.getCase(CASE_ID, false);
  var out = runSusceptibilityStage(site);

  Map.setCenter(site.center[0], site.center[1], site.center[2]);
  var pal = ['#1a9850', '#a6d96a', '#ffffbf', '#fdae61', '#d73027'];
  Map.addLayer(out.mciIndex, { min: 0.15, max: 0.85, palette: pal }, 'Tier A: MCI Susceptibility');
  Map.addLayer(out.rfIndex, { min: 0, max: 1, palette: pal }, 'Tier B: RF Susceptibility', false);
  Map.addLayer(out.highSuscMask.selfMask(), { palette: ['#990000'] }, 'High Susceptibility Slopes', false);

  print('Stage 2 Inventory Points in AOI:', out.inventoryCount);
  print('Tier A (Transferable MCI) AUC-ROC:', out.mciAUC);
  print('Tier B (Random Forest 30% Holdout) AUC-ROC:', out.rfAUC);
  print('Tier B Feature Importance:', out.rfImportance);
}
