/**
 * ============================================================================
 * Stage 5: Potential Cascading-Hazard Zonation (PCHZ) & Sub-Basin Coupling (RO2)
 * Integrates Stages 1–4 without claiming direct physical causation:
 *   1. Flood-Coupling Proximity Score F_prox in [0, 1] (exponential decay from
 *      Sentinel-1 observed flood extent along valleys / channels)
 *   2. Continuous Cascading-Hazard Potential Index (CHPI) in [0, 1]:
 *        CHPI = w_r * R_norm + w_s * S_ls + w_c * C_norm + w_f * F_prox
 *   3. 5-Class Potential Cascading-Hazard Zonation (PCHZ):
 *        0 = Low / Background
 *        1 = Isolated Landslide-Prone Slope (high S_ls, low connectivity/flood coupling)
 *        2 = Isolated Flood-Affected Zone (observed flood, low upstream slope coupling)
 *        3 = Direct Spatial Overlap Zone (high S_ls coinciding directly with flood margin)
 *        4 = Hydrologically Coupled Potential Cascading-Hazard Zone
 *            (high S_ls + high drainage connectivity + within flood-coupled sub-basin
 *             or channel coupling distance of observed flood extent)
 *   4. HydroBASINS Sub-Catchment Hotspot Table (area of each class per basin,
 *      plus upstream-to-downstream NEXT_DOWN coupling flag).
 * ============================================================================
 */

var cfg   = require('users/yahuzaabdulrazak/cascading-hazards:gee/00_config_study_areas.js');
var st1   = require('users/yahuzaabdulrazak/cascading-hazards:gee/01_rainfall_analysis.js');
var st2   = require('users/yahuzaabdulrazak/cascading-hazards:gee/02_landslide_susceptibility.js');
var st3   = require('users/yahuzaabdulrazak/cascading-hazards:gee/03_drainage_connectivity.js');
var st4   = require('users/yahuzaabdulrazak/cascading-hazards:gee/04_flood_extent_s1.js');

/**
 * Run integrated Stage 5 cascading-hazard synthesis for a given site.
 * @param {Object} site - Case object from cfg.getCase(...)
 * @param {Object} precomputed - Optional {rain, susc, conn, flood} to avoid recomputation
 */
function runCascadingStage(site, precomputed) {
  var aoi = site.aoi;
  var p = site.params;

  var rain  = precomputed ? precomputed.rain  : st1.runRainfallStage(site);
  var susc  = precomputed ? precomputed.susc  : st2.runSusceptibilityStage(site);
  var conn  = precomputed ? precomputed.conn  : st3.runConnectivityStage(site, susc.predictors.select('ndvi'));
  var flood = precomputed ? precomputed.flood : st4.runFloodStage(site);

  // Use active susceptibility layer (Tier A MCI in SHARED_DEFAULT; Tier B RF in LOCALLY_TUNED)
  var lsIndex = susc.activeIndex;
  var lsHigh = susc.highSuscMask;
  var connIndex = conn.connIndex;
  var connHigh = conn.highConnMask;
  var floodMask = flood.floodMask;

  // 1. Distance to observed flood extent (m) & Flood-Coupling Proximity Score F_prox in [0, 1]
  var distFloodM = floodMask.selfMask()
    .fastDistanceTransform(256).sqrt().multiply(p.analysisScale)
    .rename('dist_flood_m').clip(aoi);
  var floodProx = distFloodM.multiply(-1)
    .divide(p.floodCouplingRadiusM).exp().unmask(0)
    .rename('flood_proximity_score');

  // Identify HydroBASINS sub-catchments that contain observed flooding
  var floodBasinStats = floodMask.reduceRegions({
    collection: site.subBasins,
    reducer: ee.Reducer.sum(),
    scale: p.analysisScale
  });
  var floodedBasins = floodBasinStats.filter(ee.Filter.gt('sum', 10));
  var inFloodedBasin = ee.Image(0).byte().paint(floodedBasins, 1).clip(aoi)
    .rename('in_flooded_subbasin');

  // 2. Continuous Cascading-Hazard Potential Index (CHPI) in [0, 1]
  var w = p.chpiWeights;
  var chpi = rain.rainIndex.multiply(w.rain)
    .add(lsIndex.multiply(w.susceptibility))
    .add(connIndex.multiply(w.connectivity))
    .add(floodProx.multiply(w.floodProximity))
    .clamp(0, 1)
    .rename('chpi_index');

  // 3. Discrete 5-Class Potential Cascading-Hazard Zonation (PCHZ)
  //    Class 3: Direct foothill-to-floodplain interface (high S_ls within directInterfaceDistM of flood)
  //    Class 4: Hydrologically coupled upslope cascading zone (high S_ls + high C_norm + coupled to flood)
  var atFloodInterface = distFloodM.lte(p.directInterfaceDistM).unmask(0);
  var nearFlood = distFloodM.lte(p.floodCouplingRadiusM).unmask(0);
  var directOverlap = lsHigh.and(floodMask.eq(1).or(atFloodInterface));
  var coupledCascading = lsHigh.and(connHigh)
    .and(nearFlood.or(inFloodedBasin.eq(1)))
    .and(directOverlap.not());

  var pchz = ee.Image(0).byte()
    .where(lsHigh, 1)
    .where(floodMask.eq(1), 2)
    .where(directOverlap, 3)
    .where(coupledCascading, 4)
    .clip(aoi)
    .rename('pchz_class');

  // Empirical validation: fraction of mapped landslides captured in high-hazard hillslope zones (C1 + C3 + C4)
  var lsSampledPchz = pchz.sampleRegions({
    collection: susc.inventoryPoints,
    scale: p.analysisScale,
    geometries: false
  });
  var lsTotal = lsSampledPchz.size().max(1);
  var lsInHazardPct = lsSampledPchz.filter(ee.Filter.inList('pchz_class', [1, 3, 4]))
    .size().divide(lsTotal).multiply(100);
  var lsInCoupledPct = lsSampledPchz.filter(ee.Filter.inList('pchz_class', [3, 4]))
    .size().divide(lsTotal).multiply(100);

  // 4. Area breakdown by PCHZ class (km^2)
  var pixelAreaKm2 = ee.Image.pixelArea().divide(1e6);
  var classAreas = ee.Dictionary.fromLists(
    ['class0_low_km2', 'class1_isolated_ls_km2', 'class2_isolated_flood_km2',
     'class3_direct_overlap_km2', 'class4_coupled_cascading_km2'],
    [0, 1, 2, 3, 4].map(function(cls) {
      var areaVal = pchz.eq(cls).multiply(pixelAreaKm2).reduceRegion({
        reducer: ee.Reducer.sum(),
        geometry: aoi,
        scale: p.analysisScale,
        maxPixels: 1e9,
        tileScale: 4,
        bestEffort: true
      }).get('pchz_class', 0);
      return ee.Algorithms.If(areaVal, areaVal, 0);
    })
  );

  // 5. Sub-catchment hotspot table (HydroBASINS aggregation)
  var basinLayers = ee.Image.cat([
    chpi,
    rain.stack.select('rain_event_total_mm'),
    lsIndex,
    connIndex,
    pchz.eq(1).multiply(pixelAreaKm2).rename('isolated_ls_km2'),
    pchz.eq(2).multiply(pixelAreaKm2).rename('isolated_flood_km2'),
    pchz.eq(3).multiply(pixelAreaKm2).rename('direct_overlap_km2'),
    pchz.eq(4).multiply(pixelAreaKm2).rename('coupled_cascading_km2')
  ]);

  var basinSummary = basinLayers.reduceRegions({
    collection: site.subBasins.select(['HYBAS_ID', 'NEXT_DOWN', 'SUB_AREA', 'UP_AREA']),
    reducer: ee.Reducer.mean().combine({
      reducer2: ee.Reducer.sum(),
      sharedInputs: true
    }),
    scale: 90
  });

  return {
    rain: rain,
    susc: susc,
    conn: conn,
    flood: flood,
    chpi: chpi,
    pchz: pchz,
    classAreas: classAreas,
    lsInHazardPct: lsInHazardPct,
    lsInCoupledPct: lsInCoupledPct,
    basinSummary: basinSummary
  };
}

exports.runCascadingStage = runCascadingStage;

// ============================================================================
// Standalone Execution Block
// ============================================================================
var RUN_STANDALONE = false;
if (RUN_STANDALONE) {
  var CASE_ID = 'MYS_HULU_LANGAT_2021'; // Switch to 'BGD_CHA_2017'
  var site = cfg.getCase(CASE_ID, false);
  var out = runCascadingStage(site, null);

  Map.setCenter(site.center[0], site.center[1], site.center[2]);
  Map.addLayer(out.chpi,
    { min: 0.15, max: 0.85, palette: ['#ffffcc', '#feb24c', '#fd8d3c', '#e31a1c', '#800026'] },
    'Cascading-Hazard Potential Index (CHPI)', false);

  var pchzVis = {
    min: 0,
    max: 4,
    palette: [
      '#f1f5f9', // 0: Low / Background
      '#f59e0b', // 1: Isolated Landslide-Prone Slope
      '#3b82f6', // 2: Isolated Flood-Affected Zone
      '#9333ea', // 3: Direct Spatial Overlap
      '#dc2626'  // 4: Hydrologically Coupled Potential Cascading-Hazard Zone
    ]
  };
  Map.addLayer(out.pchz, pchzVis, 'PCHZ 5-Class Zonation');
  Map.addLayer(site.subBasins.style({ color: '#334155', fillColor: '00000000', width: 1 }),
    {}, 'HydroBASINS Sub-Catchments', false);

  print('Stage 5 PCHZ Area Summary (' + site.title + '):', out.classAreas);

  Export.table.toDrive({
    collection: out.basinSummary,
    description: 'Stage5_SubBasin_Hotspots_' + CASE_ID,
    folder: cfg.EXPORT_FOLDER,
    fileFormat: 'CSV'
  });
}
