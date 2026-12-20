/**
 * ============================================================================
 * Stage 6: Malaysia–Bangladesh Comparative Transferability Evaluation (RO3)
 * Runs the identical comparative GEE workflow across BOTH study areas:
 *   - Malaysia:   MYS_HULU_LANGAT_2021 (Hulu Langat / Langat Basin, Dec 2021)
 *   - Bangladesh: BGD_CHA_2017         (Chattogram–Rangamati–Bandarban, Jun 2017)
 *
 * For each country, executes TWO configurations:
 *   1. SHARED_DEFAULT  (useLocalTuning = false): Identical parameters everywhere
 *   2. LOCALLY_TUNED   (useLocalTuning = true):  Regional sensor/terrain calibration
 *
 * Exports a single comparative summary CSV (`Stage6_Transferability_Matrix.csv`)
 * quantifying AUC-ROC, S1 flood area & threshold shift, PCHZ class areas,
 * and sensitivity to local adjustment — directly populating Manuscript Tables 4–6.
 * ============================================================================
 */

var cfg = require('users/yahuzaabdulrazak/cascading-hazards:gee/00_config_study_areas.js');
var st5 = require('users/yahuzaabdulrazak/cascading-hazards:gee/05_cascading_hazard_zones.js');

/**
 * Evaluate one (caseId, useLocalTuning) pair and return a flat ee.Feature row.
 */
function evaluateRun(caseId, useLocalTuning) {
  var site = cfg.getCase(caseId, useLocalTuning);
  var res = st5.runCascadingStage(site, null);

  var aoiAreaKm2 = site.aoi.area(100).divide(1e6);
  var cAreas = res.classAreas;
  var rainStats = res.rain.stats;

  var props = ee.Dictionary({
    case_id: caseId,
    country: site.country,
    mode: useLocalTuning ? 'LOCALLY_TUNED' : 'SHARED_DEFAULT',
    aoi_area_km2: aoiAreaKm2,
    // Stage 1: Rainfall
    rain_event_mean_mm: rainStats.get('rain_event_total_mm_mean', -1),
    rain_event_p90_mm: rainStats.get('rain_event_total_mm_p90', -1),
    rain_peak24h_max_mm: rainStats.get('rain_peak_24h_mm_max', -1),
    rain_ant14d_mean_mm: rainStats.get('rain_ant_14d_mm_mean', -1),
    imerg_event_mean_mm: rainStats.get('imerg_event_total_mm_mean', -1),
    // Stage 2: Landslide Susceptibility
    inventory_points: res.susc.inventoryCount,
    mci_auc_roc: res.susc.mciAUC,
    rf_auc_roc: res.susc.rfAUC,
    // Stage 4: Flood Extent
    s1_pre_scenes: res.flood.preSceneCount,
    s1_event_scenes: res.flood.eventSceneCount,
    s1_thresh_db: res.flood.thresholdDb,
    s1_flood_area_km2: res.flood.floodAreaKm2,
    flood_val_precision: res.flood.validation.get('precision', -1),
    flood_val_recall: res.flood.validation.get('recall', -1),
    flood_val_f1: res.flood.validation.get('f1', -1),
    flood_val_iou: res.flood.validation.get('iou', -1),
    flood_val_kappa: res.flood.validation.get('kappa', -1),
    // Stage 5: Potential Cascading-Hazard Zonation (km^2) & landslide capture rate (%)
    pchz_c0_low_km2: cAreas.get('class0_low_km2', 0),
    pchz_c1_isolated_ls_km2: cAreas.get('class1_isolated_ls_km2', 0),
    pchz_c2_isolated_flood_km2: cAreas.get('class2_isolated_flood_km2', 0),
    pchz_c3_direct_overlap_km2: cAreas.get('class3_direct_overlap_km2', 0),
    pchz_c4_coupled_cascading_km2: cAreas.get('class4_coupled_cascading_km2', 0),
    ls_captured_in_c1_c3_c4_pct: res.lsInHazardPct,
    ls_captured_in_c3_c4_pct: res.lsInCoupledPct
  });

  return ee.Feature(null, props);
}

// Execute all 4 comparative runs (2 countries x 2 parameter modes)
var comparisonTable = ee.FeatureCollection([
  evaluateRun('MYS_HULU_LANGAT_2021', false),
  evaluateRun('MYS_HULU_LANGAT_2021', true),
  evaluateRun('BGD_CHA_2017', false),
  evaluateRun('BGD_CHA_2017', true)
]);

print('=== Stage 6: Malaysia vs. Bangladesh Comparative Transferability Table ===');
print(comparisonTable);

// Export unified comparison CSV to Google Drive (folder: cascading-hazards) for Manuscript Results tables
Export.table.toDrive({
  collection: comparisonTable,
  description: 'Stage6_Transferability_Comparison_MYS_BGD_v2',
  folder: cfg.EXPORT_FOLDER,
  fileFormat: 'CSV'
});

// Optional: Display Malaysia and Bangladesh PCHZ maps in split/layer preview
var previewMys = st5.runCascadingStage(cfg.getCase('MYS_HULU_LANGAT_2021', true), null);
var previewBgd = st5.runCascadingStage(cfg.getCase('BGD_CHA_2017', true), null);

var pchzVis = {
  min: 0,
  max: 4,
  palette: ['#f1f5f9', '#f59e0b', '#3b82f6', '#9333ea', '#dc2626']
};

Map.setCenter(101.83, 3.10, 10);
Map.addLayer(previewMys.pchz, pchzVis, 'Malaysia (Hulu Langat) PCHZ - Locally Tuned');
Map.addLayer(previewBgd.pchz, pchzVis, 'Bangladesh (CHA) PCHZ - Locally Tuned', false);
