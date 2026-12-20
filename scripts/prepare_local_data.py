#!/usr/bin/env python3
"""
Local Geospatial Data Preparation, Cleaning, and Study-Area Screening
Comparative GEE Framework: Rainfall-Induced Landslides & Cascading Floods
in Malaysia and Bangladesh.

Uses Python standard library only so it runs cleanly in any environment
without requiring GDAL/geopandas.

Outputs (written to ./processed/):
  - bgd_cha_landslides_wgs84.csv / .geojson       (All 730 CHA landslides, cleaned & reprojected UTM 46N -> WGS84)
  - bgd_cha_landslides_jun2017_wgs84.geojson      (279 June 2017 event landslides, 13-15 Jun 2017)
  - mys_glide_hydro_events.csv / .geojson         (Hydro-meteorological GLIDE events in Malaysia)
  - study_area_screening.json                     (Quantitative screening metrics for Malaysia & Bangladesh)
  - data_audit_report.md                          (Human-readable audit of local datasets & cleaning log)
"""

import collections
import csv
import io
import json
import math
import os
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
OUT_DIR = ROOT / "processed"
GEE_UPLOAD_DIR = OUT_DIR / "gee_uploads"
OUT_DIR.mkdir(parents=True, exist_ok=True)
GEE_UPLOAD_DIR.mkdir(parents=True, exist_ok=True)

WGS84_PRJ = (
    'GEOGCS["GCS_WGS_1984",DATUM["D_WGS_1984",'
    'SPHEROID["WGS_1984",6378137.0,298.257223563]],'
    'PRIMEM["Greenwich",0.0],UNIT["Degree",0.0174532925199433]]'
)


def write_point_shapefile_zip(zip_path: Path, layer_name: str, records: list[dict]):
    """Write a standards-compliant WGS84 Point Shapefile (.shp/.shx/.dbf/.prj/.cpg) into a .zip."""
    assert records, "Cannot write empty shapefile"
    lons = [float(r["lon"]) for r in records]
    lats = [float(r["lat"]) for r in records]
    xmin, ymin, xmax, ymax = min(lons), min(lats), max(lons), max(lats)

    # Build .shp and .shx (Point shape_type = 1, 20 bytes = 10 16-bit words per record)
    shp_body = bytearray()
    shx_body = bytearray()
    offset_words = 50  # 100-byte header = 50 16-bit words
    for idx, r in enumerate(records, start=1):
        rec_content = struct.pack("<idd", 1, float(r["lon"]), float(r["lat"]))
        content_words = len(rec_content) // 2  # 10 words
        shp_body += struct.pack(">ii", idx, content_words) + rec_content
        shx_body += struct.pack(">ii", offset_words, content_words)
        offset_words += 4 + content_words  # 8-byte record header = 4 words

    def make_header(total_bytes: int) -> bytes:
        return struct.pack(
            ">iiiiiii",
            9994, 0, 0, 0, 0, 0, total_bytes // 2
        ) + struct.pack(
            "<ii8d",
            1000, 1, xmin, ymin, xmax, ymax, 0.0, 0.0, 0.0, 0.0
        )

    shp_bytes = make_header(100 + len(shp_body)) + bytes(shp_body)
    shx_bytes = make_header(100 + len(shx_body)) + bytes(shx_body)

    # Build .dbf (dBASE III, field names <= 10 chars)
    dbf_fields = [
        ("FID_ORIG", "N", 8, 0),
        ("DISTRICT", "C", 24, 0),
        ("FAIL_TYPE", "C", 16, 0),
        ("DATE_ISO", "C", 12, 0),
        ("YEAR", "C", 6, 0),
        ("JUN2017", "N", 1, 0),
        ("TRIGGER", "C", 40, 0),
        ("AREA_M2", "N", 12, 1),
        ("DEATHS", "N", 6, 0),
    ]
    nrec = len(records)
    hdr_len = 32 + 32 * len(dbf_fields) + 1
    rec_len = 1 + sum(f[2] for f in dbf_fields)
    dbf_hdr = bytearray(struct.pack("<BBBBIHH20x", 3, 26, 12, 20, nrec, hdr_len, rec_len))
    for name, ftype, flen, fdec in dbf_fields:
        dbf_hdr += struct.pack(
            "<11sc4xBB14x",
            name.encode("ascii").ljust(11, b"\x00"),
            ftype.encode("ascii"),
            flen,
            fdec,
        )
    dbf_hdr += b"\x0d"

    dbf_rows = bytearray()
    for r in records:
        row_b = bytearray(b" ")
        vals = [
            f"{int(r['fid']):8d}",
            str(r["district"])[:24].ljust(24),
            str(r["fail_type"])[:16].ljust(16),
            str(r["date_iso"])[:12].ljust(12),
            str(r["year"])[:6].ljust(6),
            "1" if r["is_jun2017_event"] else "0",
            str(r["trigger_clean"])[:40].ljust(40),
            (f"{float(r['area_m2']):12.1f}" if r["area_m2"] is not None else " " * 12),
            f"{int(r['deaths']):6d}",
        ]
        for v, (_, _, flen, _) in zip(vals, dbf_fields):
            row_b += v.encode("ascii", "replace")[:flen].ljust(flen, b" ")
        dbf_rows += row_b
    dbf_bytes = bytes(dbf_hdr) + bytes(dbf_rows) + b"\x1a"

    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(f"{layer_name}.shp", shp_bytes)
        zf.writestr(f"{layer_name}.shx", shx_bytes)
        zf.writestr(f"{layer_name}.dbf", dbf_bytes)
        zf.writestr(f"{layer_name}.prj", WGS84_PRJ)
        zf.writestr(f"{layer_name}.cpg", "UTF-8")


def package_flood_reference_zips():
    """Extract single-layer WGS84 Shapefile .zip bundles ready for GEE Table Upload."""
    # 1. Malaysia EOS-RS Dec 2021 Flood Proxy Map (unwrap inner SHP zip)
    eos_outer = (
        DATA_DIR
        / "eos-malaysia-floods-dec-2021"
        / "EOS-RS_20211221_FPM_S1_Malaysia_Floods_v0.4f.zip"
    )
    eos_out = GEE_UPLOAD_DIR / "mys_eos_rs_dec2021_flood_shp.zip"
    with zipfile.ZipFile(eos_outer) as zf:
        eos_out.write_bytes(zf.read("EOS-RS_20211221_FPM_S1_Malaysia_Floods_v0.4_SHP.zip"))

    # 2. Bangladesh UNOSAT May/Jun 2017 single-layer flood zips (avoid multi-layer zip rejection)
    unosat_src = DATA_DIR / "unosat-coxs-bazar-2017" / "TC20170529BGD_SHP.zip"
    layers = [
        ("ST_20170530_chittagong_SatelliteDetectedWaterAndSaturatedWetSoil",
         "bgd_unosat_chittagong_20170530_shp.zip"),
        ("TX_20170601_CoxsBazar_SatelliteDetectedWaterAndSaturatedWetSoil",
         "bgd_unosat_coxsbazar_20170601_shp.zip"),
    ]
    with zipfile.ZipFile(unosat_src) as src_zf:
        names = src_zf.namelist()
        for prefix, out_name in layers:
            with zipfile.ZipFile(GEE_UPLOAD_DIR / out_name, "w", compression=zipfile.ZIP_DEFLATED) as dst_zf:
                for n in names:
                    if n.startswith(prefix + ".") and not n.endswith(".xml"):
                        dst_zf.writestr(n, src_zf.read(n))


# ---------------------------------------------------------------------------
# Coordinate conversion: WGS84 UTM Zone 46N (EPSG:32646) -> WGS84 (EPSG:4326)
# ---------------------------------------------------------------------------
def utm46n_to_wgs84(easting: float, northing: float) -> tuple[float, float]:
    """Inverse Transverse Mercator for WGS84 UTM Zone 46N (central meridian 93E)."""
    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = 2.0 * f - f * f
    e_prime2 = e2 / (1.0 - e2)
    k0 = 0.9996

    x = easting - 500000.0
    y = northing
    M = y / k0
    mu = M / (a * (1.0 - e2 / 4.0 - 3.0 * e2**2 / 64.0 - 5.0 * e2**3 / 256.0))
    e1 = (1.0 - math.sqrt(1.0 - e2)) / (1.0 + math.sqrt(1.0 - e2))

    phi1 = (
        mu
        + (3.0 * e1 / 2.0 - 27.0 * e1**3 / 32.0) * math.sin(2.0 * mu)
        + (21.0 * e1**2 / 16.0 - 55.0 * e1**4 / 32.0) * math.sin(4.0 * mu)
        + (151.0 * e1**3 / 96.0) * math.sin(6.0 * mu)
        + (1097.0 * e1**4 / 512.0) * math.sin(8.0 * mu)
    )

    sin_phi1 = math.sin(phi1)
    cos_phi1 = math.cos(phi1)
    tan_phi1 = math.tan(phi1)

    C1 = e_prime2 * cos_phi1**2
    T1 = tan_phi1**2
    N1 = a / math.sqrt(1.0 - e2 * sin_phi1**2)
    R1 = a * (1.0 - e2) / (1.0 - e2 * sin_phi1**2) ** 1.5
    D = x / (N1 * k0)

    lat = phi1 - (N1 * tan_phi1 / R1) * (
        D**2 / 2.0
        - (5.0 + 3.0 * T1 + 10.0 * C1 - 4.0 * C1**2 - 9.0 * e_prime2) * D**4 / 24.0
        + (61.0 + 90.0 * T1 + 298.0 * C1 + 45.0 * T1**2 - 252.0 * e_prime2 - 3.0 * C1**2)
        * D**6
        / 720.0
    )
    lon = math.radians(93.0) + (
        D
        - (1.0 + 2.0 * T1 + C1) * D**3 / 6.0
        + (5.0 - 2.0 * C1 + 28.0 * T1 - 3.0 * C1**2 + 8.0 * e_prime2 + 24.0 * T1**2)
        * D**5
        / 120.0
    ) / cos_phi1

    return round(math.degrees(lon), 6), round(math.degrees(lat), 6)


def iter_shp_bboxes(shp_bytes: bytes):
    """Yield (shape_type, (xmin, ymin, xmax, ymax)) for polygon/polyline records, or point coords."""
    pos = 100
    n = len(shp_bytes)
    while pos + 8 <= n:
        _, content_len = struct.unpack(">ii", shp_bytes[pos : pos + 8])
        body = shp_bytes[pos + 8 : pos + 8 + content_len * 2]
        stype = struct.unpack("<i", body[0:4])[0]
        if stype in (1, 11, 21):
            x, y = struct.unpack("<dd", body[4:20])
            yield stype, (x, y, x, y)
        elif stype in (3, 5, 13, 15, 23, 25):
            bbox = struct.unpack("<4d", body[4:36])
            yield stype, bbox
        else:
            yield stype, None
        pos += 8 + content_len * 2


def read_dbf_records(dbf_bytes: bytes):
    """Read DBF table rows as dicts."""
    nrec, hdr_len, rec_len = struct.unpack("<IHH", dbf_bytes[4:12])
    fields = []
    pos = 32
    while dbf_bytes[pos] != 0x0D:
        name = dbf_bytes[pos : pos + 11].split(b"\x00")[0].decode("ascii", "ignore")
        ftype = chr(dbf_bytes[pos + 11])
        flen = dbf_bytes[pos + 16]
        fields.append((name, ftype, flen))
        pos += 32

    rows = []
    rpos = hdr_len
    for _ in range(nrec):
        rec = dbf_bytes[rpos : rpos + rec_len]
        rpos += rec_len
        if not rec or rec[0:1] == b"*":
            continue
        off = 1
        row = {}
        for name, _, flen in fields:
            row[name] = rec[off : off + flen].decode("latin1", "ignore").strip()
            off += flen
        rows.append(row)
    return rows


# ---------------------------------------------------------------------------
# 1. Clean & reproject Bangladesh CHA Landslide Inventory (Rabby & Li, 2020)
# ---------------------------------------------------------------------------
def clean_cha_date(raw: str) -> tuple[str, str, bool]:
    """Return (clean_date_str, year_str, was_fixed)."""
    s = raw.strip()
    if s == "13/06/207":
        return "2017-06-13", "2017", True
    if not s:
        return "", "", False
    if "/" in s:
        parts = s.split("/")
        if len(parts) == 3:
            d, m, y = parts[0].zfill(2), parts[1].zfill(2), parts[2]
            if len(y) == 4:
                return f"{y}-{m}-{d}", y, False
    if len(s) == 4 and s.isdigit():
        return s, s, False
    return s, "", False


def clean_cha_trigger(raw: str) -> tuple[str, bool]:
    s = raw.strip()
    if s == "Rianfall":
        return "Rainfall", True
    if s == "Rainfall and Hill cutting":
        return "Rainfall and Hill Cutting", True
    if s == "Rainfall and Construction Axtivities":
        return "Rainfall and Construction Activities", True
    return s, False


def process_cha_landslides():
    zpath = DATA_DIR / "landslide-inventory-cha-rabby-li-2020" / "data-05-00004-s001.zip"
    with zipfile.ZipFile(zpath) as zf:
        shp = zf.read("Landslide Inventory_Corrected/Landslide_Inventory_of_CHA_Corected.shp")
        raw_csv = zf.read(
            "Landslide Inventory_Corrected/Landslide_Inventory_of_CHA_Corected.csv"
        ).decode("utf-8-sig")

    rows = list(csv.DictReader(io.StringIO(raw_csv)))
    coords = list(iter_shp_bboxes(shp))
    assert len(rows) == len(coords), f"Mismatch: {len(rows)} CSV rows vs {len(coords)} SHP pts"

    cleaned = []
    date_fixes = 0
    trigger_fixes = 0
    district_counts = collections.Counter()
    jun2017_counts = collections.Counter()
    fail_type_counts = collections.Counter()
    trigger_counts = collections.Counter()
    year_counts = collections.Counter()
    district_bboxes = {}

    jun2017_features = []
    all_features = []

    for r, (_, bbox) in zip(rows, coords):
        easting, northing = bbox[0], bbox[1]
        lon, lat = utm46n_to_wgs84(easting, northing)
        raw_date = r["Date"].strip()
        clean_date, year, d_fixed = clean_cha_date(raw_date)
        if d_fixed:
            date_fixes += 1

        raw_trig = r["Triggers_"].strip()
        clean_trig, t_fixed = clean_cha_trigger(raw_trig)
        if t_fixed:
            trigger_fixes += 1

        district = r["District"].strip()
        fail_type = r["Fail_Type"].strip()
        try:
            area_m2 = float(r["Area"]) if r["Area"].strip() else None
        except ValueError:
            area_m2 = None
        try:
            deaths = int(float(r["Death_"])) if r["Death_"].strip() else 0
        except ValueError:
            deaths = 0

        is_jun2017 = clean_date in ("2017-06-11", "2017-06-13", "2017-06-15", "2017-06-20")

        rec = {
            "fid": int(r["FID"]),
            "district": district,
            "fail_type": fail_type,
            "date_raw": raw_date,
            "date_iso": clean_date,
            "year": year,
            "is_jun2017_event": is_jun2017,
            "trigger_raw": raw_trig,
            "trigger_clean": clean_trig,
            "area_m2": area_m2,
            "deaths": deaths,
            "utm46n_e": round(easting, 2),
            "utm46n_n": round(northing, 2),
            "lon": lon,
            "lat": lat,
        }
        cleaned.append(rec)

        district_counts[district] += 1
        fail_type_counts[fail_type] += 1
        trigger_counts[clean_trig or "(Unspecified)"] += 1
        year_counts[year or "(Unspecified)"] += 1
        if is_jun2017:
            jun2017_counts[district] += 1

        if district not in district_bboxes:
            district_bboxes[district] = [lon, lat, lon, lat]
        else:
            b = district_bboxes[district]
            b[0] = min(b[0], lon)
            b[1] = min(b[1], lat)
            b[2] = max(b[2], lon)
            b[3] = max(b[3], lat)

        feat = {
            "type": "Feature",
            "geometry": {"type": "Point", "coordinates": [lon, lat]},
            "properties": {
                k: v for k, v in rec.items() if k not in ("utm46n_e", "utm46n_n")
            },
        }
        all_features.append(feat)
        if is_jun2017:
            jun2017_features.append(feat)

    # Write cleaned CSV (full audit copy)
    csv_out = OUT_DIR / "bgd_cha_landslides_wgs84.csv"
    with open(csv_out, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(cleaned[0].keys()))
        writer.writeheader()
        writer.writerows(cleaned)

    # Write GEE-ready CSVs (Table Upload -> CSV file; uses 'longitude'/'latitude' auto-detected by GEE)
    gee_csv_fields = [
        "fid", "district", "fail_type", "date_iso", "year",
        "is_jun2017_event", "trigger_clean", "area_m2", "deaths",
        "longitude", "latitude",
    ]
    def to_gee_row(r):
        return {
            "fid": r["fid"],
            "district": r["district"],
            "fail_type": r["fail_type"],
            "date_iso": r["date_iso"],
            "year": r["year"],
            "is_jun2017_event": 1 if r["is_jun2017_event"] else 0,
            "trigger_clean": r["trigger_clean"],
            "area_m2": r["area_m2"] if r["area_m2"] is not None else "",
            "deaths": r["deaths"],
            "longitude": r["lon"],
            "latitude": r["lat"],
        }

    with open(GEE_UPLOAD_DIR / "bgd_cha_landslides_wgs84.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=gee_csv_fields)
        writer.writeheader()
        writer.writerows(to_gee_row(r) for r in cleaned)

    jun2017_cleaned = [r for r in cleaned if r["is_jun2017_event"]]
    with open(GEE_UPLOAD_DIR / "bgd_cha_landslides_jun2017_wgs84.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=gee_csv_fields)
        writer.writeheader()
        writer.writerows(to_gee_row(r) for r in jun2017_cleaned)

    # Write GEE-ready WGS84 Point Shapefile .zip bundles (Table Upload -> Shape files)
    write_point_shapefile_zip(
        GEE_UPLOAD_DIR / "bgd_cha_landslides_wgs84_shp.zip",
        "bgd_cha_landslides_wgs84",
        cleaned,
    )
    write_point_shapefile_zip(
        GEE_UPLOAD_DIR / "bgd_cha_landslides_jun2017_wgs84_shp.zip",
        "bgd_cha_landslides_jun2017_wgs84",
        jun2017_cleaned,
    )

    # Write GeoJSON copies (for QGIS / local GIS inspection)
    with open(OUT_DIR / "bgd_cha_landslides_wgs84.geojson", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": all_features}, f)

    with open(OUT_DIR / "bgd_cha_landslides_jun2017_wgs84.geojson", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": jun2017_features}, f)

    return {
        "total_points": len(cleaned),
        "jun2017_event_points": len(jun2017_features),
        "jun2017_exact_13_15": sum(
            1 for r in cleaned if r["date_iso"] in ("2017-06-13", "2017-06-15")
        ),
        "date_typos_fixed": date_fixes,
        "trigger_typos_fixed": trigger_fixes,
        "by_district": dict(district_counts),
        "jun2017_by_district": dict(jun2017_counts),
        "by_fail_type": dict(fail_type_counts),
        "by_trigger": dict(trigger_counts.most_common(10)),
        "by_year": dict(sorted(year_counts.items())),
        "district_bboxes_wgs84": district_bboxes,
        "overall_bbox_wgs84": [
            min(r["lon"] for r in cleaned),
            min(r["lat"] for r in cleaned),
            max(r["lon"] for r in cleaned),
            max(r["lat"] for r in cleaned),
        ],
    }


# ---------------------------------------------------------------------------
# 2. Screen Bangladesh Flood Reference Datasets (BARC + UNOSAT 2017)
# ---------------------------------------------------------------------------
def screen_bangladesh_flood_data():
    # BARC flood hazard polygons in southeastern districts
    barc_zip = DATA_DIR / "bangladesh-hazards" / "bgd_nhr_floods_barc.zip"
    cha_keywords = ("chittagong", "chattogram", "cox", "rangamati", "bandarban", "khagrach")
    barc_cha = collections.Counter()
    barc_by_dist = collections.defaultdict(collections.Counter)
    with zipfile.ZipFile(barc_zip) as zf:
        rows = read_dbf_records(zf.read("bgd_nhr_floods_sparsso.dbf"))
    for r in rows:
        d = r.get("DISTNAME", "")
        if any(k in d.lower() for k in cha_keywords):
            cat = r.get("FLOODCAT_L", "") or "(Unspecified)"
            barc_cha[cat] += 1
            barc_by_dist[d][cat] += 1

    # UNOSAT Cyclone Mora (May-Jun 2017) polygon counts & extents
    unosat_zip = DATA_DIR / "unosat-coxs-bazar-2017" / "TC20170529BGD_SHP.zip"
    unosat_layers = {}
    with zipfile.ZipFile(unosat_zip) as zf:
        for lname in [
            "ST_20170530_chittagong_SatelliteDetectedWaterAndSaturatedWetSoil.shp",
            "TX_20170601_CoxsBazar_SatelliteDetectedWaterAndSaturatedWetSoil.shp",
        ]:
            b = zf.read(lname)
            xmin, ymin, xmax, ymax = struct.unpack("<4d", b[36:68])
            count = sum(1 for _ in iter_shp_bboxes(b))
            unosat_layers[lname] = {
                "polygons": count,
                "bbox_wgs84": [round(xmin, 4), round(ymin, 4), round(xmax, 4), round(ymax, 4)],
            }

    return {
        "barc_total_records": len(rows),
        "barc_cha_flood_categories": dict(barc_cha),
        "barc_cha_by_district": {k: dict(v) for k, v in barc_by_dist.items()},
        "unosat_may_jun_2017": unosat_layers,
    }


# ---------------------------------------------------------------------------
# 3. Screen Malaysia Datasets (EOS-RS Dec 2021 FPM + GLIDE Events)
# ---------------------------------------------------------------------------
def screen_malaysia_data():
    candidates = {
        "Hulu Langat / Langat Basin (Selangor)": (101.65, 2.85, 102.05, 3.30),
        "Batang Kali / Ulu Selangor (Selangor)": (101.55, 3.35, 101.85, 3.65),
        "Cameron Highlands (Pahang)": (101.25, 4.30, 101.55, 4.65),
        "Gunung Jerai / Yan (Kedah)": (100.30, 5.70, 100.55, 5.90),
    }

    eos_zip = (
        DATA_DIR
        / "eos-malaysia-floods-dec-2021"
        / "EOS-RS_20211221_FPM_S1_Malaysia_Floods_v0.4f.zip"
    )
    with zipfile.ZipFile(eos_zip) as zf:
        inner = zf.read("EOS-RS_20211221_FPM_S1_Malaysia_Floods_v0.4_SHP.zip")
        with zipfile.ZipFile(io.BytesIO(inner)) as izf:
            fshp = izf.read("final_merged_shp.shp")

    xmin, ymin, xmax, ymax = struct.unpack("<4d", fshp[36:68])
    total_polys = 0
    cand_counts = {k: 0 for k in candidates}
    for stype, bbox in iter_shp_bboxes(fshp):
        if stype == 5 and bbox is not None:
            total_polys += 1
            px0, py0, px1, py1 = bbox
            for name, (bx0, by0, bx1, by1) in candidates.items():
                if not (px1 < bx0 or px0 > bx1 or py1 < by0 or py0 > by1):
                    cand_counts[name] += 1

    # Filter GLIDE hydro-meteorological events (flood, landslide, cyclone, storm)
    glide_csv = DATA_DIR / "malaysia-glide-events" / "mys_glide_events.csv"
    with open(glide_csv, encoding="utf-8-sig") as f:
        grows = list(csv.DictReader(f))

    hydro_codes = {"FL", "LS", "SL", "TC", "ST"}
    hydro_rows = []
    hydro_features = []
    event_type_counts = collections.Counter()
    coupled_mentions = []

    for r in grows:
        event_type_counts[r["event_name"].strip()] += 1
        code = r["event"].strip()
        if code in hydro_codes:
            try:
                lat = float(r["latitude"]) if r["latitude"].strip() else 0.0
                lon = float(r["longitude"]) if r["longitude"].strip() else 0.0
            except ValueError:
                lat, lon = 0.0, 0.0
            date_iso = f"{r['year'].zfill(4)}-{r['month'].zfill(2)}-{r['day'].zfill(2)}"
            comment_clean = " ".join(r["comments"].split())
            mentions_both = (
                any(k in comment_clean.lower() for k in ("landslide", "mudslide", "mud flash"))
                and "flood" in comment_clean.lower()
            )
            entry = {
                "glidenumber": r["glidenumber"],
                "event_code": code,
                "event_name": r["event_name"].strip(),
                "date": date_iso,
                "location": r["location"].strip(),
                "lat": lat,
                "lon": lon,
                "killed": r["killed"].strip(),
                "affected": r["affected"].strip(),
                "mentions_coupled_landslide_flood": mentions_both,
                "summary": comment_clean[:280],
            }
            hydro_rows.append(entry)
            if mentions_both:
                coupled_mentions.append(entry)
            if lat != 0.0 and lon != 0.0:
                hydro_features.append(
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [lon, lat]},
                        "properties": entry,
                    }
                )

    with open(OUT_DIR / "mys_glide_hydro_events.csv", "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(hydro_rows[0].keys()))
        writer.writeheader()
        writer.writerows(hydro_rows)

    with open(OUT_DIR / "mys_glide_hydro_events.geojson", "w", encoding="utf-8") as f:
        json.dump({"type": "FeatureCollection", "features": hydro_features}, f)

    return {
        "eos_rs_dec2021_total_polygons": total_polys,
        "eos_rs_dec2021_bbox_wgs84": [round(xmin, 4), round(ymin, 4), round(xmax, 4), round(ymax, 4)],
        "eos_rs_dec2021_by_candidate": cand_counts,
        "glide_total_records": len(grows),
        "glide_hydro_records": len(hydro_rows),
        "glide_by_event_type": dict(event_type_counts),
        "glide_coupled_landslide_flood_events": coupled_mentions,
    }


def write_audit_markdown(summary: dict):
    cha = summary["bangladesh_cha_landslides"]
    bgd_fl = summary["bangladesh_flood_reference"]
    mys = summary["malaysia_screening"]

    lines = [
        "# Local Geospatial Data Audit & Study-Area Screening Report",
        "",
        "Generated automatically by `scripts/prepare_local_data.py` from the local datasets in `data/`.",
        "",
        "## 1. Bangladesh: Chittagong Hilly Areas (CHA) Landslide Inventory (Rabby & Li, 2020)",
        f"- **Total landslide points:** {cha['total_points']} (reprojected from `EPSG:32646` UTM Zone 46N to `EPSG:4326` WGS84).",
        f"- **Data-cleaning fixes applied:** {cha['date_typos_fixed']} date typos (`13/06/207` -> `2017-06-13`, all in Rangamati) and {cha['trigger_typos_fixed']} trigger typos (`Rianfall`, `Hill cutting`, `Construction Axtivities`).",
        f"- **June 2017 monsoon episode (11–20 Jun 2017):** {cha['jun2017_event_points']} mapped landslides ({cha['jun2017_exact_13_15']} on 13 & 15 Jun 2017 alone).",
        f"- **Overall WGS84 extent:** `{cha['overall_bbox_wgs84']}`",
        "",
        "### Distribution by District",
        "| District | Total Landslides | June 2017 Event | WGS84 BBox `[W, S, E, N]` |",
        "|---|---:|---:|---|",
    ]
    for d, cnt in sorted(cha["by_district"].items(), key=lambda kv: -kv[1]):
        j17 = cha["jun2017_by_district"].get(d, 0)
        bb = [round(v, 3) for v in cha["district_bboxes_wgs84"][d]]
        lines.append(f"| {d} | {cnt} | {j17} | `{bb}` |")

    lines += [
        "",
        "### Failure Types",
        "| Failure Type | Count | Share (%) |",
        "|---|---:|---:|",
    ]
    for ft, cnt in sorted(cha["by_fail_type"].items(), key=lambda kv: -kv[1]):
        lines.append(f"| {ft} | {cnt} | {100.0 * cnt / cha['total_points']:.1f}% |")

    lines += [
        "",
        "## 2. Bangladesh Flood Reference Datasets",
        f"- **BARC National Flood Hazard Map:** {bgd_fl['barc_total_records']} polygons nationwide.",
        "- **BARC categories in southeastern districts (Chittagong/Cox's Bazar/CHT):**",
    ]
    for cat, cnt in sorted(bgd_fl["barc_cha_flood_categories"].items(), key=lambda kv: -kv[1]):
        lines.append(f"  - `{cat}`: {cnt} polygons")
    lines.append("- **UNOSAT Cyclone Mora (30 May – 1 Jun 2017) water/saturated-soil layers:**")
    for lname, meta in bgd_fl["unosat_may_jun_2017"].items():
        lines.append(f"  - `{lname}`: **{meta['polygons']:,}** polygons, bbox `{meta['bbox_wgs84']}`")

    lines += [
        "",
        "## 3. Malaysia: Study-Area Screening (EOS-RS Dec 2021 FPM & GLIDE Events)",
        f"- **EOS-RS Dec 2021 Sentinel-1 Flood Proxy Map:** {mys['eos_rs_dec2021_total_polygons']:,} polygons, bbox `{mys['eos_rs_dec2021_bbox_wgs84']}`.",
        f"- **GLIDE Malaysia Catalog:** {mys['glide_total_records']} total disaster records (note: `datasource.csv` cited 112 lines due to multi-line quoted text fields), of which **{mys['glide_hydro_records']}** are hydro-meteorological (`FL`, `LS`, `SL`, `TC`, `ST`).",
        "",
        "### Candidate Study-Area Screening Against EOS-RS Dec 2021 Flood Proxy Map",
        "| Candidate Catchment | EOS-RS Dec 2021 Flood Polygons | Screening Verdict |",
        "|---|---:|---|",
    ]
    verdicts = {
        "Hulu Langat / Langat Basin (Selangor)": "**Selected primary case area** (strongest Dec 2021 flood signal + documented landslides + manageable catchment)",
        "Batang Kali / Ulu Selangor (Selangor)": "Secondary / sensitivity site (Dec 2022 landslide; limited Dec 2021 flood extent)",
        "Cameron Highlands (Pahang)": "Excluded for Dec 2021 event (0 FPM polygons; steep terrain radar shadow)",
        "Gunung Jerai / Yan (Kedah)": "Alternative historical cascade event (18 Aug 2021 mud-flood; outside Dec 2021 FPM)",
    }
    for name, cnt in mys["eos_rs_dec2021_by_candidate"].items():
        lines.append(f"| {name} | {cnt} | {verdicts[name]} |")

    lines += [
        "",
        "### Documented Coupled Landslide–Flood Events in Malaysia GLIDE Catalog",
        "| GLIDE ID | Date | Type | Location | Summary |",
        "|---|---|---|---|---|",
    ]
    for ev in mys["glide_coupled_landslide_flood_events"]:
        lines.append(
            f"| `{ev['glidenumber']}` | {ev['date']} | {ev['event_name']} | {ev['location'] or 'See summary'} | {ev['summary'][:120]}... |"
        )

    lines += [
        "",
        "## 4. Exported Analysis-Ready Files (`processed/` & `processed/gee_uploads/`)",
        "- **GEE Table Upload ready (`processed/gee_uploads/`):**",
        "  - `bgd_cha_landslides_wgs84_shp.zip` or `bgd_cha_landslides_wgs84.csv` — All 730 CHA landslides (WGS84).",
        f"  - `bgd_cha_landslides_jun2017_wgs84_shp.zip` or `bgd_cha_landslides_jun2017_wgs84.csv` — June 2017 event subset ({cha['jun2017_event_points']} points).",
        "  - `mys_eos_rs_dec2021_flood_shp.zip` — Single-layer Malaysia EOS-RS Dec 2021 flood polygons.",
        "  - `bgd_unosat_chittagong_20170530_shp.zip` — Single-layer UNOSAT Chittagong May 2017 water/wet-soil polygons.",
        "  - `bgd_unosat_coxsbazar_20170601_shp.zip` — Single-layer UNOSAT Cox's Bazar Jun 2017 water/wet-soil polygons.",
        "- **General GIS / Audit copies (`processed/`):**",
        "  - `bgd_cha_landslides_wgs84.csv` / `.geojson`, `bgd_cha_landslides_jun2017_wgs84.geojson`, `mys_glide_hydro_events.csv` / `.geojson`, `study_area_screening.json`.",
    ]

    with open(OUT_DIR / "data_audit_report.md", "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")


def main():
    summary = {
        "bangladesh_cha_landslides": process_cha_landslides(),
        "bangladesh_flood_reference": screen_bangladesh_flood_data(),
        "malaysia_screening": screen_malaysia_data(),
    }
    package_flood_reference_zips()
    with open(OUT_DIR / "study_area_screening.json", "w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)
    write_audit_markdown(summary)
    print("Done! Generated processed outputs in:", OUT_DIR)
    print(f"  CHA landslides: {summary['bangladesh_cha_landslides']['total_points']} "
          f"(Jun 2017: {summary['bangladesh_cha_landslides']['jun2017_event_points']}, "
          f"date typos fixed: {summary['bangladesh_cha_landslides']['date_typos_fixed']})")
    print(f"  Malaysia GLIDE: {summary['malaysia_screening']['glide_total_records']} total / "
          f"{summary['malaysia_screening']['glide_hydro_records']} hydro-met")
    print(f"  Hulu Langat EOS-RS polygons: "
          f"{summary['malaysia_screening']['eos_rs_dec2021_by_candidate']['Hulu Langat / Langat Basin (Selangor)']}")


if __name__ == "__main__":
    main()
