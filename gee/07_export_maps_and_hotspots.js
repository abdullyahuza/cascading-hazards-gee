/**
 * ============================================================================
 * Stage 7 (FIXED STANDALONE v2 — ZERO require() DEPENDENCIES, PROJECTION-LOCKED)
 * Publication Map Exports, Interactive Legends & Sub-Basin Hotspot Tables
 *
 * Why this standalone v2 fixes the blank CHPI / zero-flood export issue:
 *   1. Self-contained v2 code (does not depend on stale modular scripts in GEE repo).
 *   2. Explicitly pins native 30 m / 90 m projections BEFORE focal_median(50 m),
 *      connectedPixelCount(), and fastDistanceTransform(), preventing GEE from
 *      evaluating them at default 1-degree or 90 m mosaic projections.
 *   3. Unmasks connectivity & CHPI safely and prints a Console Sanity Check
 *      (CHPI mean, C2 Flood km2, C4 Coupled km2) so you can verify non-zero
 *      outputs immediately before running the Tasks tab exports.
 * ============================================================================
 */

var PREVIEW_CASE = 'MYS_HULU_LANGAT_2021'; // Switch to 'BGD_CHA_2017' to preview Bangladesh
var EXPORT_FOLDER = 'cascading-hazards';   // Target Google Drive folder for all exports

var USER_ASSETS = {
  bgdLandslideInventory: 'projects/omega-vigil-504106-f4/assets/bgd_cha_landslides_wgs84_shp',
  mysFloodReference: 'projects/omega-vigil-504106-f4/assets/mys_eos_rs_dec2021_flood_shp',
  bgdFloodReference: 'projects/omega-vigil-504106-f4/assets/bgd_unosat_chittagong_20170530_shp'
};

var DATASETS = {
  CHIRPS: 'UCSB-CHG/CHIRPS/DAILY',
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

var CASES = {
  MYS_HULU_LANGAT_2021: {
    id: 'MYS_HULU_LANGAT_2021',
    country: 'Malaysia',
    bbox: [101.65, 2.85, 102.05, 3.30],
    center: [101.83, 3.10, 10],
    hydroBasinLevel: 'hybas_10',
    eventWindow: { start: '2021-12-16', end: '2021-12-23' },
    preEventS1: { start: '2021-10-01', end: '2021-12-12' },
    eventS1: { start: '2021-12-18', end: '2021-12-24' },
    preEventS2: { start: '2021-06-01', end: '2021-12-10' },
    landslideInventory: null,
    referenceLandslidePoints: [
      { lon: 101.7975, lat: 3.1167 },
      { lon: 101.7673, lat: 3.1857 },
      { lon: 101.7717, lat: 3.1967 }
    ],
    params: {
      scale: 30,
      s1DiffThreshDb: -3.0,
      s1MaxEventDb: -19.5,
      s1MaxSlopeDeg: 5.0,
      streamUpaThreshKm2: 0.75,
      suscHighThresh: 0.60,
      suscMinSlopeDeg: 8.0,
      connHighThresh: 0.55,
      directInterfaceDistM: 90,
      floodCouplingRadiusM: 1000
    }
  },
  BGD_CHA_2017: {
    id: 'BGD_CHA_2017',
    country: 'Bangladesh',
    bbox: [91.55, 21.50, 92.56, 23.15],
    center: [92.12, 22.38, 9],
    hydroBasinLevel: 'hybas_9',
    eventWindow: { start: '2017-06-11', end: '2017-06-18' },
    preEventS1: { start: '2017-03-01', end: '2017-05-20' },
    eventS1: { start: '2017-06-12', end: '2017-06-22' },
    preEventS2: { start: '2017-01-01', end: '2017-05-20' },
    landslideInventory: USER_ASSETS.bgdLandslideInventory,
    referenceLandslidePoints: [],
    params: {
      scale: 30,
      s1DiffThreshDb: -2.5,
      s1MaxEventDb: -19.0,
      s1MaxSlopeDeg: 6.0,
      streamUpaThreshKm2: 1.5,
      suscHighThresh: 0.60,
      suscMinSlopeDeg: 8.0,
      connHighThresh: 0.55,
      directInterfaceDistM: 90,
      floodCouplingRadiusM: 1000
    }
  }
};

function normPct(img, aoi, scale) {
  var single = img.select(0);
  var bandName = ee.String(single.bandNames().get(0));
  var stats = single.reduceRegion({
    reducer: ee.Reducer.percentile([2, 98]),
    geometry: aoi,
    scale: scale || 90,
    maxPixels: 1e9,
    bestEffort: true
  });
  var loVal = ee.Algorithms.If(stats.contains('p2'), stats.get('p2'), stats.get(bandName.cat('_p2'), 0));
  var hiVal = ee.Algorithms.If(stats.contains('p98'), stats.get('p98'), stats.get(bandName.cat('_p98'), 1));
  var lo = ee.Number(ee.Algorithms.If(loVal, loVal, 0));
  var hi = ee.Number(ee.Algorithms.If(hiVal, hiVal, 1));
  return single.subtract(lo).divide(hi.subtract(lo).max(1e-6)).clamp(0, 1);
}

function buildCaseOutputs(caseId, exportScaleM) {
  var c = CASES[caseId];
  var p = c.params;
  var aoiRect = ee.Geometry.Rectangle(c.bbox, null, false);
  var subBasins = ee.FeatureCollection(
    c.hydroBasinLevel === 'hybas_9' ? DATASETS.HYDROBASINS_L9 : DATASETS.HYDROBASINS_L10
  ).filterBounds(aoiRect);
  var aoi = subBasins.geometry().dissolve();

  var proj30 = ee.Projection('EPSG:4326').atScale(30);
  var proj90 = ee.Projection('EPSG:4326').atScale(90);

  // --- Stage 1: Rainfall ---
  var chirps = ee.ImageCollection(DATASETS.CHIRPS).filterBounds(aoi).select('precipitation');
  var evStart = ee.Date(c.eventWindow.start);
  var evEnd = ee.Date(c.eventWindow.end).advance(1, 'day');
  var evTotal = chirps.filterDate(evStart, evEnd).sum().rename('rain_event_total_mm').clip(aoi);
  var peak24 = chirps.filterDate(evStart, evEnd).max().clip(aoi);
  var ant14 = chirps.filterDate(evStart.advance(-14, 'day'), evStart).sum().clip(aoi);
  var rainIndex = normPct(evTotal, aoi, 5000).multiply(0.45)
    .add(normPct(peak24, aoi, 5000).multiply(0.35))
    .add(normPct(ant14, aoi, 5000).multiply(0.20))
    .unmask(0.5).clamp(0, 1).rename('rain_index');

  // --- Stage 2: RF Landslide Susceptibility (projection-locked) ---
  var demCol = ee.ImageCollection(DATASETS.DEM).filterBounds(aoi).select('DEM');
  var dem = demCol.mosaic().setDefaultProjection(demCol.first().projection()).rename('elevation').clip(aoi);
  var terrain = ee.Terrain.products(dem);
  var slopeDeg = terrain.select('slope').rename('slope_deg');
  var aspectDeg = terrain.select('aspect').rename('aspect_deg');
  var laplacian = dem.convolve(ee.Kernel.laplacian8({ normalize: false })).abs().rename('curvature_mag');

  var merit = ee.Image(DATASETS.MERIT_HYDRO).clip(aoi);
  var upaKm2 = merit.select('upa').unmask(0.0081).max(0.0081);
  var handM = merit.select('hnd').unmask(0).max(0);
  var slopeRad = slopeDeg.multiply(Math.PI / 180).max(0.01);
  var twi = upaKm2.multiply(1e6).divide(90).divide(slopeRad.tan()).log().rename('twi');
  var spi = upaKm2.multiply(1e6).divide(90).multiply(slopeRad.tan()).max(1e-3).log().rename('spi');

  // Pin 90 m projection on 1-band byte channelMask (tiny memory footprint, exact 90 m distances)
  var channelMask = upaKm2.gte(p.streamUpaThreshKm2).byte().reproject(proj90);
  var distChannelM = channelMask.fastDistanceTransform(128).sqrt().multiply(90)
    .unmask(5000).toFloat().rename('dist_drainage_m').clip(aoi);

  var s2 = ee.ImageCollection(DATASETS.S2_SR)
    .filterBounds(aoi).filterDate(c.preEventS2.start, c.preEventS2.end)
    .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', 45))
    .map(function(img) {
      var scl = img.select('SCL');
      var ok = scl.neq(3).and(scl.neq(8)).and(scl.neq(9)).and(scl.neq(10)).and(scl.neq(11));
      return img.updateMask(ok).divide(10000);
    }).median().setDefaultProjection(proj30).clip(aoi);
  var ndvi = s2.normalizedDifference(['B8', 'B4']).rename('ndvi').unmask(0.5);
  var ndmi = s2.normalizedDifference(['B8', 'B11']).rename('ndmi').unmask(0.2);

  var wc = ee.ImageCollection(DATASETS.WORLDCOVER).first().select('Map').clip(aoi);
  var lcWeight = wc.remap([10,20,30,40,50,60,70,80,90,95,100],
    [0.35,0.55,0.65,0.70,0.85,0.95,0.10,0.00,0.15,0.10,0.40], 0.50).rename('lc_susc_weight');
  var nonWater = wc.neq(80);

  var predictors = ee.Image.cat([dem, slopeDeg, aspectDeg, laplacian, twi, spi, distChannelM, ndvi, ndmi, lcWeight]);
  var lsPoints = c.landslideInventory
    ? ee.FeatureCollection(c.landslideInventory).filterBounds(aoi)
    : ee.FeatureCollection(DATASETS.NASA_GLC).filterBounds(aoi).merge(
        ee.FeatureCollection(c.referenceLandslidePoints.map(function(pt) {
          return ee.Feature(ee.Geometry.Point([pt.lon, pt.lat]));
        }))
      );

  var negPoints = ee.FeatureCollection.randomPoints({
    region: aoi.difference(lsPoints.geometry().buffer(500), 100),
    points: lsPoints.size().max(30),
    seed: 42
  }).map(function(f) { return f.set('label', 0); });
  var sampled = predictors.sampleRegions({
    collection: lsPoints.map(function(f) { return f.set('label', 1); }).merge(negPoints),
    properties: ['label'],
    scale: 30,
    geometries: false
  }).randomColumn('rand', 42);

  var rf = ee.Classifier.smileRandomForest({ numberOfTrees: 150, minLeafPopulation: 3, seed: 42 })
    .setOutputMode('PROBABILITY')
    .train({ features: sampled.filter(ee.Filter.lt('rand', 0.7)), classProperty: 'label', inputProperties: predictors.bandNames() });
  var lsIndex = predictors.classify(rf).multiply(nonWater).unmask(0).clamp(0, 1).rename('ls_susc_rf');
  var lsHigh = lsIndex.gte(p.suscHighThresh).and(slopeDeg.gte(p.suscMinSlopeDeg));

  // --- Stage 3: Drainage Connectivity (unmasked, projection-safe) ---
  var slopeFrac = slopeRad.tan().clamp(0.005, 1.0);
  var wFactor = ee.Image(1.0).subtract(ndvi.clamp(0, 0.9).multiply(0.85)).clamp(0.15, 1.0);
  var dUp = wFactor.multiply(slopeFrac).multiply(upaKm2.multiply(1e6).sqrt());
  var dDn = distChannelM.max(30).divide(wFactor.multiply(slopeFrac));
  var icRaw = dUp.divide(dDn.max(1e-3)).log10();
  var connIndex = normPct(icRaw, aoi, 90).multiply(0.45)
    .add(distChannelM.multiply(-1).divide(500).exp().multiply(0.35))
    .add(handM.multiply(-1).divide(30).exp().multiply(0.20))
    .unmask(0).clamp(0, 1).rename('drainage_connectivity_index');
  var connHigh = connIndex.gte(p.connHighThresh);

  // --- Stage 4: Same-Orbit Dual-VH Flood Extent (projection-locked at 30 m BEFORE focal/connectedPixelCount!) ---
  var s1Base = ee.ImageCollection(DATASETS.S1_GRD)
    .filterBounds(aoi)
    .filter(ee.Filter.eq('instrumentMode', 'IW'))
    .filter(ee.Filter.listContains('transmitterReceiverPolarisation', 'VH'))
    .filter(ee.Filter.eq('resolution_meters', 10));
  var preCol = s1Base.filterDate(c.preEventS1.start, c.preEventS1.end).select('VH');
  var evCol = s1Base.filterDate(c.eventS1.start, c.eventS1.end).select('VH');

  function sameOrbitPair(passName) {
    var pPre = preCol.filter(ee.Filter.eq('orbitProperties_pass', passName));
    var pEv = evCol.filter(ee.Filter.eq('orbitProperties_pass', passName));
    var hasBoth = pPre.size().gt(0).and(pEv.size().gt(0));
    var preMed = pPre.median().setDefaultProjection(proj30).focal_median(50, 'circle', 'meters');
    var evMin = pEv.min().setDefaultProjection(proj30).focal_median(50, 'circle', 'meters');
    var pairImg = ee.Image.cat([evMin.subtract(preMed).rename('diff'), evMin.rename('ev')]).toFloat();
    var emptyImg = ee.Image.constant([0, 0]).rename(['diff', 'ev']).toFloat().updateMask(ee.Image(0));
    return ee.Image(ee.Algorithms.If(hasBoth, pairImg, emptyImg));
  }
  var orbitMerged = ee.ImageCollection([sameOrbitPair('ASCENDING'), sameOrbitPair('DESCENDING')])
    .min().setDefaultProjection(proj30).clip(aoi);
  var flatMask = slopeDeg.lte(p.s1MaxSlopeDeg);
  var nonPermWater = ee.Image(DATASETS.JRC_GSW).select('occurrence').unmask(0).clip(aoi).lt(80);
  // Avoid forced .reproject(proj30) before fastDistanceTransform so Map tiles & Exports stay <10 MiB
  var rawFlood = orbitMerged.select('diff').lte(p.s1DiffThreshDb)
    .and(orbitMerged.select('ev').lte(p.s1MaxEventDb))
    .and(flatMask).and(nonPermWater)
    .byte();
  var minPatchPx = exportScaleM <= 30 ? 8 : 2; // ~0.72 ha at both 30 m and 60 m
  var connPx = rawFlood.selfMask().connectedPixelCount(12, true);
  var floodMask = rawFlood.and(connPx.gte(minPatchPx)).unmask(0).byte().clip(aoi).rename('flood_mask');

  // --- Stage 5: CHPI & 5-Class PCHZ ---
  // Neighborhood 64 px = 1,920 m at 30 m (exceeds 1,000 m coupling radius while cutting tile halo 16x)
  var pxSizeM = ee.Image.pixelArea().sqrt();
  var distFloodM = floodMask.fastDistanceTransform(64).sqrt().multiply(pxSizeM)
    .unmask(99999).toFloat().clip(aoi);
  var floodProx = distFloodM.multiply(-1).divide(p.floodCouplingRadiusM).exp().unmask(0);

  var floodedBasins = floodMask.reduceRegions({ collection: subBasins, reducer: ee.Reducer.sum(), scale: 30, tileScale: 4 })
    .filter(ee.Filter.gt('sum', 10));
  var inFloodedBasin = ee.Image(0).byte().paint(floodedBasins, 1).clip(aoi);

  var chpi = rainIndex.multiply(0.20)
    .add(lsIndex.multiply(0.30))
    .add(connIndex.multiply(0.25))
    .add(floodProx.multiply(0.25))
    .unmask(0).clamp(0, 1).clip(aoi).rename('chpi_index');

  var directOverlap = lsHigh.and(floodMask.eq(1).or(distFloodM.lte(p.directInterfaceDistM)));
  var coupledCascading = lsHigh.and(connHigh)
    .and(distFloodM.lte(p.floodCouplingRadiusM).or(inFloodedBasin.eq(1)))
    .and(directOverlap.not());

  var pchz = ee.Image(0).byte()
    .where(lsHigh, 1)
    .where(floodMask.eq(1), 2)
    .where(directOverlap, 3)
    .where(coupledCascading, 4)
    .clip(aoi).rename('pchz_class');

  // Pre-export Console Sanity Check
  var pxKm2 = ee.Image.pixelArea().divide(1e6);
  var checkStats = ee.Image.cat([
    chpi,
    pchz.eq(1).multiply(pxKm2).rename('c1_km2'),
    pchz.eq(2).multiply(pxKm2).rename('c2_flood_km2'),
    pchz.eq(3).multiply(pxKm2).rename('c3_interface_km2'),
    pchz.eq(4).multiply(pxKm2).rename('c4_coupled_km2')
  ]).reduceRegion({
    reducer: ee.Reducer.mean().combine({ reducer2: ee.Reducer.sum(), sharedInputs: true }),
    geometry: aoi,
    scale: exportScaleM,
    maxPixels: 1e9,
    tileScale: 4,
    bestEffort: true
  });
  print('SANITY CHECK (' + caseId + ' @ ' + exportScaleM + 'm):', checkStats);

  // 1. Sub-Basin Hotspot Table (at 60 m so small flood patches are preserved!)
  var basinSummary = ee.Image.cat([
    chpi,
    evTotal,
    lsIndex,
    connIndex,
    pchz.eq(1).multiply(pxKm2).rename('isolated_ls_km2'),
    pchz.eq(2).multiply(pxKm2).rename('isolated_flood_km2'),
    pchz.eq(3).multiply(pxKm2).rename('direct_overlap_km2'),
    pchz.eq(4).multiply(pxKm2).rename('coupled_cascading_km2')
  ]).reduceRegions({
    collection: subBasins.select(['HYBAS_ID', 'NEXT_DOWN', 'SUB_AREA', 'UP_AREA']),
    reducer: ee.Reducer.mean().combine({ reducer2: ee.Reducer.sum(), sharedInputs: true }),
    scale: exportScaleM,
    tileScale: 4
  }).sort('coupled_cascading_km2_sum', false);

  Export.table.toDrive({
    collection: basinSummary,
    description: 'Stage5_SubBasin_Hotspots_v2_' + caseId,
    folder: EXPORT_FOLDER,
    fileFormat: 'CSV'
  });

  // 2. Styled RGB GeoTIFFs (explicitly masked to basin AOI with white background outside)
  var PCHZ_PAL = ['#f1f5f9', '#f59e0b', '#3b82f6', '#9333ea', '#dc2626'];
  var CHPI_PAL = ['#ffffcc', '#fed976', '#fd8d3c', '#e31a1c', '#800026'];

  Export.image.toDrive({
    image: pchz.visualize({ min: 0, max: 4, palette: PCHZ_PAL }),
    description: 'Map_PCHZ_RGB_v2_' + caseId,
    folder: EXPORT_FOLDER,
    region: aoi.bounds(),
    scale: exportScaleM,
    maxPixels: 1e9
  });

  Export.image.toDrive({
    image: chpi.visualize({ min: 0.15, max: 0.85, palette: CHPI_PAL }),
    description: 'Map_CHPI_RGB_v2_' + caseId,
    folder: EXPORT_FOLDER,
    region: aoi.bounds(),
    scale: exportScaleM,
    maxPixels: 1e9
  });

  return { c: c, aoi: aoi, subBasins: subBasins, lsPoints: lsPoints, pchz: pchz, chpi: chpi, basinSummary: basinSummary };
}

var mysOut = buildCaseOutputs('MYS_HULU_LANGAT_2021', 30);
var bgdOut = buildCaseOutputs('BGD_CHA_2017', 60);

// Interactive preview with Legend
var active = PREVIEW_CASE === 'MYS_HULU_LANGAT_2021' ? mysOut : bgdOut;
Map.setCenter(active.c.center[0], active.c.center[1], active.c.center[2]);
Map.setOptions('TERRAIN');
Map.addLayer(active.pchz, { min: 0, max: 4, palette: ['#f1f5f9', '#f59e0b', '#3b82f6', '#9333ea', '#dc2626'] },
  active.c.country + ' PCHZ (v2)');
Map.addLayer(active.chpi, { min: 0.15, max: 0.85, palette: ['#ffffcc', '#fed976', '#fd8d3c', '#e31a1c', '#800026'] },
  active.c.country + ' CHPI (v2)', false);
Map.addLayer(active.subBasins.style({ color: '#1e293b', fillColor: '00000000', width: 1.2 }), {}, 'HydroBASINS');
Map.addLayer(active.lsPoints.style({ color: '#0f172a', fillColor: '#fde047', pointSize: 3 }), {}, 'Landslides');
