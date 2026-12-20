/**
 * ============================================================================
 * Stage 3: Hillslope-to-Drainage Connectivity Modeling (RO2)
 * Quantifies how strongly landslide-prone slopes are hydrologically connected
 * to river channels and downstream floodplains using MERIT Hydro (~90 m) and
 * Copernicus GLO-30 DEM:
 *   1. Perennial Drainage Network (MERIT Hydro upstream area >= threshold)
 *   2. Distance to Nearest Drainage Channel (D_ch, metres)
 *   3. Height Above Nearest Drainage (HAND, metres)
 *   4. Borselli-style Index of Connectivity (IC) proxy:
 *        IC = log10( D_up / D_dn )
 *      where D_up = W_avg * S_avg * sqrt(A_up) (upslope sediment/runoff potential)
 *      and   D_dn = D_ch / (W_dn * S_dn)      (downslope travel impedance to channel)
 *   5. Normalized Composite Drainage Connectivity Index C_norm in [0, 1].
 * ============================================================================
 */

var cfg = require('users/yahuzaabdulrazak/cascading-hazards:gee/00_config_study_areas.js');

/**
 * Compute drainage connectivity layers for a study area.
 * @param {Object} site - Case object from cfg.getCase(...)
 * @param {ee.Image} optionalNdvi - Pre-event NDVI from Stage 2 (if omitted, uses constant C-factor proxy)
 */
function runConnectivityStage(site, optionalNdvi) {
  var aoi = site.aoi;

  var merit = ee.Image(cfg.DATASETS.MERIT_HYDRO).clip(aoi);
  var upaKm2 = merit.select('upa').max(0.0081);       // upstream drainage area (km^2)
  var handM = merit.select('hnd').max(0).rename('hand_m');
  var riverWthM = merit.select('wth').max(0).rename('river_width_m');

  var demCol = ee.ImageCollection(cfg.DATASETS.DEM).filterBounds(aoi).select('DEM');
  var dem = demCol.mosaic().setDefaultProjection(demCol.first().projection()).clip(aoi);
  var slopeDeg = ee.Terrain.products(dem).select('slope');
  // Sine of slope (clamped to [0.005, 1.0] per Cavalli et al. 2013 IC formulation)
  var slopeFrac = slopeDeg.multiply(Math.PI / 180).tan().clamp(0.005, 1.0);

  // Impedance / roughness weighting factor W in [0.1, 1.0] (lower vegetation -> lower impedance -> higher W)
  var wFactor = optionalNdvi
    ? ee.Image(1.0).subtract(optionalNdvi.clamp(0, 0.9).multiply(0.85)).clamp(0.15, 1.0)
    : ee.Image.constant(0.5);

  // 1. Channel network extraction from MERIT Hydro
  var channelMask = upaKm2.gte(site.params.streamUpaThreshKm2).rename('drainage_channel');

  // 2. Euclidean distance to nearest channel (m) via fastDistanceTransform on 90 m MERIT grid
  var distChannelM = channelMask.selfMask()
    .fastDistanceTransform(256).sqrt().multiply(90)
    .rename('dist_channel_m').clip(aoi);

  // 3. Borselli / Cavalli Index of Connectivity (IC) GEE approximation
  //    D_up = W * S * sqrt(A_up_m2)
  //    D_dn = max(distChannelM, 30) / (W * S)
  var upaM2 = upaKm2.multiply(1e6);
  var dUp = wFactor.multiply(slopeFrac).multiply(upaM2.sqrt());
  var dDn = distChannelM.max(30).divide(wFactor.multiply(slopeFrac));
  var icRaw = dUp.divide(dDn.max(1e-3)).log10().rename('connectivity_ic_raw');

  // 4. Normalized component scores in [0, 1]
  //    Proximity to channel (decays exponentially with distance scale connectivityDistMaxM)
  var proxChannel = distChannelM.multiply(-1)
    .divide(site.params.connectivityDistMaxM).exp().rename('conn_prox_channel');

  //    Low vertical relief above drainage channel (HAND decay)
  var handCoupling = handM.multiply(-1)
    .divide(site.params.connectivityHandMaxM).exp().rename('conn_hand_score');

  //    Normalized Borselli IC
  var icNorm = cfg.normalizePercentile(icRaw, aoi, 90).rename('conn_ic_norm');

  // 5. Composite Hillslope-to-Drainage Connectivity Index C_norm in [0, 1]
  //    Blends IC (0.45), channel proximity (0.35), and HAND coupling (0.20)
  var connIndex = icNorm.multiply(0.45)
    .add(proxChannel.multiply(0.35))
    .add(handCoupling.multiply(0.20))
    .clamp(0, 1)
    .rename('drainage_connectivity_index');

  var highConnMask = connIndex.gte(site.params.connectivityHighThresh)
    .rename('high_connectivity_mask');

  var stack = ee.Image.cat([
    upaKm2.rename('upa_km2'),
    handM,
    riverWthM,
    channelMask,
    distChannelM,
    icRaw,
    icNorm,
    proxChannel,
    handCoupling,
    connIndex,
    highConnMask
  ]);

  return {
    stack: stack,
    channelMask: channelMask,
    distChannelM: distChannelM,
    handM: handM,
    icRaw: icRaw,
    connIndex: connIndex,
    highConnMask: highConnMask
  };
}

exports.runConnectivityStage = runConnectivityStage;

// ============================================================================
// Standalone Execution Block
// ============================================================================
var RUN_STANDALONE = false;
if (RUN_STANDALONE) {
  var CASE_ID = 'MYS_HULU_LANGAT_2021';
  var site = cfg.getCase(CASE_ID, false);
  var out = runConnectivityStage(site, null);

  Map.setCenter(site.center[0], site.center[1], site.center[2]);
  Map.addLayer(out.connIndex,
    { min: 0.1, max: 0.9, palette: ['#f7fcf5', '#74c476', '#238b45', '#00441b'] },
    'Drainage Connectivity Index (C_norm)');
  Map.addLayer(out.icRaw,
    { min: -4, max: 2, palette: ['#440154', '#21918c', '#fde725'] },
    'Borselli IC Proxy (log10)', false);
  Map.addLayer(out.channelMask.selfMask(),
    { palette: ['#0284c7'] },
    'MERIT Hydro Drainage Network');
}
