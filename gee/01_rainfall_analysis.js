/**
 * ============================================================================
 * Stage 1: Rainfall Conditioning Analysis (RO1)
 * Computes event rainfall accumulation, peak 24 h / 72 h intensity, antecedent
 * rainfall (7-, 14-, 30-day pre-event totals), and standardized anomaly from
 * CHIRPS Daily (~5.5 km) and GPM IMERG v07 (~11 km).
 * ============================================================================
 */

// --- Update module path to your GEE repository when running standalone ---
var cfg = require('users/yahuzaabdulrazak/cascading-hazards:gee/00_config_study_areas.js');

/**
 * Build Stage 1 rainfall layers and basin summary statistics.
 * @param {Object} site - Case object returned by cfg.getCase(...)
 */
function runRainfallStage(site) {
  var aoi = site.aoi;
  var evStart = ee.Date(site.eventWindow.start);
  var evEnd = ee.Date(site.eventWindow.end).advance(1, 'day'); // exclusive end

  var chirps = ee.ImageCollection(cfg.DATASETS.CHIRPS)
    .filterBounds(aoi)
    .select('precipitation');

  // 1. Event-window total and peak daily (24h) rainfall from CHIRPS
  var evCol = chirps.filterDate(evStart, evEnd);
  var eventTotalMm = evCol.sum().rename('rain_event_total_mm').clip(aoi);
  var peak24hMm = evCol.max().rename('rain_peak_24h_mm').clip(aoi);

  // Rolling 3-day (72h) maximum rainfall across the event window
  var nDays = evEnd.difference(evStart, 'day').toInt();
  var roll3List = ee.List.sequence(0, nDays.subtract(3).max(0)).map(function(d) {
    var s = evStart.advance(d, 'day');
    return chirps.filterDate(s, s.advance(3, 'day')).sum();
  });
  var peak72hMm = ee.ImageCollection.fromImages(roll3List).max()
    .rename('rain_peak_72h_mm').clip(aoi);

  // 2. Antecedent rainfall accumulations (7, 14, 30 days strictly before eventStart)
  var ant7Mm = chirps.filterDate(evStart.advance(-7, 'day'), evStart).sum()
    .rename('rain_ant_7d_mm').clip(aoi);
  var ant14Mm = chirps.filterDate(evStart.advance(-14, 'day'), evStart).sum()
    .rename('rain_ant_14d_mm').clip(aoi);
  var ant30Mm = chirps.filterDate(evStart.advance(-30, 'day'), evStart).sum()
    .rename('rain_ant_30d_mm').clip(aoi);

  // 3. Climatological baseline (2001-2020) for the same calendar month -> rainfall ratio
  var eventMonth = evStart.get('month');
  var climMonthly = ee.ImageCollection(
    ee.List.sequence(site.params.climStartYear, site.params.climEndYear).map(function(yr) {
      var mStart = ee.Date.fromYMD(yr, eventMonth, 1);
      return chirps.filterDate(mStart, mStart.advance(1, 'month')).sum();
    })
  );
  var climMeanMm = climMonthly.mean().rename('rain_clim_month_mean_mm').clip(aoi);
  var eventPlusAnt7 = eventTotalMm.add(ant7Mm).rename('rain_event_plus_7d_mm');
  var rainRatio = eventTotalMm.divide(climMeanMm.max(1)).rename('rain_event_to_clim_ratio');

  // 4. GPM IMERG v07 cross-check (30-min precipitation rate mm/hr -> multiply by 0.5 hr)
  var imergCol = ee.ImageCollection(cfg.DATASETS.GPM_IMERG)
    .filterBounds(aoi)
    .filterDate(evStart, evEnd)
    .select('precipitation');
  var imergEventTotalMm = imergCol.map(function(img) {
    return img.multiply(0.5);
  }).sum().rename('imerg_event_total_mm').clip(aoi);
  var imergPeakRateMmHr = imergCol.max().rename('imerg_peak_30min_mmhr').clip(aoi);

  // 5. Normalized Composite Rainfall Conditioning Index R_norm in [0, 1]
  //    Equal blend of normalized event total (0.45), peak 24h (0.35), and 14-day antecedent (0.20)
  var rEventN = cfg.normalizePercentile(eventTotalMm, aoi, 5000);
  var rPeakN = cfg.normalizePercentile(peak24hMm, aoi, 5000);
  var rAnt14N = cfg.normalizePercentile(ant14Mm, aoi, 5000);
  var rainIndex = rEventN.multiply(0.45)
    .add(rPeakN.multiply(0.35))
    .add(rAnt14N.multiply(0.20))
    .clamp(0, 1)
    .rename('rain_conditioning_index');

  var stack = ee.Image.cat([
    eventTotalMm,
    peak24hMm,
    peak72hMm,
    ant7Mm,
    ant14Mm,
    ant30Mm,
    eventPlusAnt7,
    climMeanMm,
    rainRatio,
    imergEventTotalMm,
    imergPeakRateMmHr,
    rainIndex
  ]);

  // Basin-level summary statistics (mean, p90, max)
  var stats = stack.reduceRegion({
    reducer: ee.Reducer.mean().combine({
      reducer2: ee.Reducer.percentile([90]),
      sharedInputs: true
    }).combine({
      reducer2: ee.Reducer.max(),
      sharedInputs: true
    }),
    geometry: aoi,
    scale: 5000,
    maxPixels: 1e8,
    bestEffort: true
  });

  // Daily catchment-mean rainfall time series (30 days pre-event through event end)
  var tsCol = chirps.filterDate(evStart.advance(-30, 'day'), evEnd);

  return {
    stack: stack,
    rainIndex: rainIndex,
    stats: stats,
    dailySeries: tsCol
  };
}

exports.runRainfallStage = runRainfallStage;

// ============================================================================
// Standalone Execution Block (set RUN_STANDALONE = true in GEE Code Editor)
// ============================================================================
var RUN_STANDALONE = false;
if (RUN_STANDALONE) {
  var CASE_ID = 'MYS_HULU_LANGAT_2021'; // Switch to 'BGD_CHA_2017' for Bangladesh
  var site = cfg.getCase(CASE_ID, false);
  var out = runRainfallStage(site);

  Map.setCenter(site.center[0], site.center[1], site.center[2]);
  Map.addLayer(out.stack.select('rain_event_total_mm'),
    { min: 50, max: 450, palette: ['#f7fbff', '#6baed6', '#2171b5', '#08306b'] },
    'Event Rainfall Total (CHIRPS, mm)');
  Map.addLayer(out.stack.select('rain_ant_14d_mm'),
    { min: 20, max: 300, palette: ['#fff5eb', '#fd8d3c', '#a63603'] },
    '14-Day Antecedent Rainfall (mm)', false);
  Map.addLayer(out.rainIndex,
    { min: 0, max: 1, palette: ['#ffffcc', '#a1dab4', '#41b6c4', '#225ea8'] },
    'Normalized Rainfall Conditioning Index', false);
  Map.addLayer(site.aoi, { color: 'black' }, 'Study Basin AOI', false);

  print('Stage 1 Rainfall Summary (' + site.title + '):', out.stats);

  var chart = ui.Chart.image.series({
    imageCollection: out.dailySeries,
    region: site.aoi,
    reducer: ee.Reducer.mean(),
    scale: 5000
  }).setOptions({
    title: 'Daily Basin-Mean CHIRPS Rainfall: ' + site.title,
    hAxis: { title: 'Date' },
    vAxis: { title: 'Rainfall (mm/day)' },
    series: { 0: { color: '#1d4ed8' } }
  });
  print(chart);

  Export.table.toDrive({
    collection: ee.FeatureCollection([ee.Feature(null, out.stats).set('case_id', CASE_ID)]),
    description: 'Stage1_Rainfall_Stats_' + CASE_ID,
    folder: cfg.EXPORT_FOLDER,
    fileFormat: 'CSV'
  });
}
