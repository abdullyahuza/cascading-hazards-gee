#!/usr/bin/env python3
"""
Render publication-grade framed spatial cascading-hazard maps (PCHZ & CHPI)
from verified v2 GEE GeoTIFF exports and HydroBASINS sub-basin hotspot CSVs.

Uses system libtiff.so.6 (via ctypes) for fast BigTIFF/LZW decoding and
Ghostscript PostScript Level 3 (/ASCII85Decode + /FlateDecode colorimage)
for crisp 220-DPI raster+vector cartography.

Outputs:
  Composite 4-panel manuscript figure:
    - figures/fig6_spatial_hazard_maps.png
  Standalone individual framed maps:
    - figures/individual/fig6a_mys_pchz_map.png
    - figures/individual/fig6b_mys_chpi_map.png
    - figures/individual/fig6c_bgd_pchz_map.png
    - figures/individual/fig6d_bgd_chpi_map.png
"""

import base64
import csv
import ctypes
import json
import math
import struct
import subprocess
import tempfile
import zlib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
GEE_OUT = ROOT / "cascading-hazards"
FIG_DIR = ROOT / "figures"
IND_DIR = FIG_DIR / "individual"
FIG_DIR.mkdir(parents=True, exist_ok=True)
IND_DIR.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------------------
# Fast BigTIFF Reader via system libtiff.so.6
# ---------------------------------------------------------------------------
_libtiff = ctypes.CDLL("libtiff.so.6")
_libtiff.TIFFSetWarningHandler.argtypes = [ctypes.c_void_p]
_libtiff.TIFFSetWarningHandler(None)
_libtiff.TIFFOpen.argtypes = [ctypes.c_char_p, ctypes.c_char_p]
_libtiff.TIFFOpen.restype = ctypes.c_void_p
_libtiff.TIFFClose.argtypes = [ctypes.c_void_p]
_libtiff.TIFFReadRGBAImageOriented.argtypes = [
    ctypes.c_void_p,
    ctypes.c_uint32,
    ctypes.c_uint32,
    ctypes.POINTER(ctypes.c_uint32),
    ctypes.c_int,
    ctypes.c_int,
]
_libtiff.TIFFReadRGBAImageOriented.restype = ctypes.c_int


def read_geotiff_rgba(path: Path) -> tuple[int, int, tuple[float, float, float, float], bytes]:
    """Return (width, height, (lon_min, lat_min, lon_max, lat_max), rgba_bytes_topleft)."""
    data = path.read_bytes()
    bo = "<" if data[:2] == b"II" else ">"
    magic = struct.unpack(bo + "H", data[2:4])[0]
    tags = {}
    if magic == 43:  # BigTIFF
        ifd_off = struct.unpack(bo + "Q", data[8:16])[0]
        n = struct.unpack(bo + "Q", data[ifd_off : ifd_off + 8])[0]
        for i in range(n):
            e = ifd_off + 8 + i * 20
            tag, typ, cnt = struct.unpack(bo + "HHQ", data[e : e + 12])
            raw = data[e + 12 : e + 20]
            if tag in (256, 257):
                tags[tag] = struct.unpack(bo + ("I" if typ == 4 else "H"), raw[: (4 if typ == 4 else 2)])[0]
            elif tag in (33550, 33922):
                off = struct.unpack(bo + "Q", raw)[0]
                tags[tag] = struct.unpack(bo + "d" * cnt, data[off : off + 8 * cnt])
    else:  # Classic TIFF
        ifd_off = struct.unpack(bo + "I", data[4:8])[0]
        n = struct.unpack(bo + "H", data[ifd_off : ifd_off + 2])[0]
        for i in range(n):
            e = ifd_off + 2 + i * 12
            tag, typ, cnt, val = struct.unpack(bo + "HHII", data[e : e + 12])
            if tag in (256, 257):
                tags[tag] = val
            elif tag in (33550, 33922):
                tags[tag] = struct.unpack(bo + "d" * cnt, data[val : val + 8 * cnt])

    w, h = tags[256], tags[257]
    sc, tie = tags[33550], tags[33922]
    lon_min = tie[3]
    lat_max = tie[4]
    lon_max = lon_min + w * sc[0]
    lat_min = lat_max - h * sc[1]

    tif = _libtiff.TIFFOpen(str(path).encode(), b"r")
    if not tif:
        raise RuntimeError(f"Failed to open TIFF: {path}")
    buf = (ctypes.c_uint32 * (w * h))()
    ok = _libtiff.TIFFReadRGBAImageOriented(tif, w, h, buf, 1, 0)  # ORIENTATION_TOPLEFT = 1
    _libtiff.TIFFClose(tif)
    if not ok:
        raise RuntimeError(f"TIFFReadRGBAImageOriented failed: {path}")
    return w, h, (lon_min, lat_min, lon_max, lat_max), bytes(buf)


# Discrete PCHZ priority map (highest hazard priority wins during block downsampling
# so narrow 30 m flood & direct interface corridors never disappear when scaled!)
PCHZ_PRIORITY = {
    (147, 51, 234): 5,   # C3 Direct Interface (#9333ea)
    (220, 38, 38): 4,    # C4 Coupled Cascading (#dc2626)
    (59, 130, 246): 3,   # C2 Isolated Flood (#3b82f6)
    (245, 158, 11): 2,   # C1 Isolated Landslide (#f59e0b)
    (241, 245, 249): 1,  # C0 Low / Background (#f1f5f9)
    (0, 0, 0): 0,        # Masked outside basin AOI -> white
}


def downsample_pchz_priority(w: int, h: int, rgba: bytes, factor: int) -> tuple[int, int, bytes]:
    """Priority-preserving block downsampling for discrete PCHZ RGB rasters."""
    nw = w // factor
    nh = h // factor
    out = bytearray(nw * nh * 3)
    prio = PCHZ_PRIORITY
    mv = memoryview(rgba)
    row_stride = w * 4
    o_idx = 0
    for y in range(nh):
        y0 = y * factor
        for x in range(nw):
            x0 = x * factor
            best_p = 0
            best_rgb = (255, 255, 255)
            for dy in range(factor):
                base = (y0 + dy) * row_stride + x0 * 4
                for dx in range(factor):
                    p = base + dx * 4
                    rgb = (mv[p], mv[p + 1], mv[p + 2])
                    pr = prio.get(rgb, 0)
                    if pr > best_p:
                        best_p = pr
                        best_rgb = rgb
                        if pr == 5:
                            break
                if best_p == 5:
                    break
            out[o_idx] = best_rgb[0]
            out[o_idx + 1] = best_rgb[1]
            out[o_idx + 2] = best_rgb[2]
            o_idx += 3
    return nw, nh, bytes(out)


def downsample_chpi_clean(w: int, h: int, rgba: bytes, factor: int) -> tuple[int, int, bytes]:
    """Box-average downsampling for continuous CHPI, ignoring outside-AOI black pixels to prevent dark halos."""
    nw = w // factor
    nh = h // factor
    out = bytearray(nw * nh * 3)
    mv = memoryview(rgba)
    row_stride = w * 4
    o_idx = 0
    for y in range(nh):
        y0 = y * factor
        for x in range(nw):
            x0 = x * factor
            sr = sg = sb = cnt = 0
            for dy in range(factor):
                base = (y0 + dy) * row_stride + x0 * 4
                for dx in range(factor):
                    p = base + dx * 4
                    r, g, b = mv[p], mv[p + 1], mv[p + 2]
                    if r or g or b:
                        sr += r
                        sg += g
                        sb += b
                        cnt += 1
            if cnt > 0:
                out[o_idx] = sr // cnt
                out[o_idx + 1] = sg // cnt
                out[o_idx + 2] = sb // cnt
            else:
                out[o_idx] = 255
                out[o_idx + 1] = 255
                out[o_idx + 2] = 255
            o_idx += 3
    return nw, nh, bytes(out)


# ---------------------------------------------------------------------------
# Sub-basin Polygons & Top Hotspots Loader
# ---------------------------------------------------------------------------
def load_subbasins(csv_path: Path) -> list[dict]:
    basins = []
    with open(csv_path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            geo = json.loads(r[".geo"])
            rings = []
            if geo["type"] == "Polygon":
                rings.append(geo["coordinates"][0])
            elif geo["type"] == "MultiPolygon":
                for poly in geo["coordinates"]:
                    rings.append(poly[0])
            main_ring = max(rings, key=len)
            lons = [pt[0] for pt in main_ring]
            lats = [pt[1] for pt in main_ring]
            cx = 0.5 * ((min(lons) + max(lons)) / 2.0 + sum(lons) / len(lons))
            cy = 0.5 * ((min(lats) + max(lats)) / 2.0 + sum(lats) / len(lats))
            c3 = float(r["direct_overlap_km2_sum"])
            c4 = float(r["coupled_cascading_km2_sum"])
            basins.append({
                "id": r["HYBAS_ID"],
                "rings": rings,
                "cx": cx,
                "cy": cy,
                "sub_area": float(r["SUB_AREA"]),
                "c3": c3,
                "c4": c4,
                "c34": c3 + c4,
                "chpi": float(r["chpi_index_mean"]),
            })
    basins.sort(key=lambda b: b["c34"], reverse=True)
    return basins


# ---------------------------------------------------------------------------
# PostScript Level 3 Cartographic Canvas (Raster + Crisp Vector Overlays)
# ---------------------------------------------------------------------------
def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def ps_escape(text: str) -> str:
    repl = {
        "\u2013": "-",
        "\u2014": "--",
        "\u2264": "<=",
        "\u2265": ">=",
        "\u2022": "\xb7",
        "\u00b0": "\xb0",
        "\u00b2": "\xb2",
        "\u00d7": "\xd7",
    }
    for k, v in repl.items():
        text = text.replace(k, v)
    out = []
    for ch in text:
        code = ord(ch)
        if ch in ("\\", "(", ")"):
            out.append("\\" + ch)
        elif 32 <= code <= 126:
            out.append(ch)
        elif 160 <= code <= 255:
            out.append(f"\\{code:03o}")
        else:
            out.append("?")
    return "".join(out)


class CartoCanvas:
    """PostScript Level 3 canvas supporting embedded RGB rasters + crisp cartographic vectors."""

    def __init__(self, width: int, height: int, bg: str = "#ffffff"):
        self.w = width
        self.h = height
        r, g, b = hex_to_rgb(bg)
        self.ps = [
            "%!PS-Adobe-3.0",
            f"%%BoundingBox: 0 0 {width} {height}",
            f"<< /PageSize [{width} {height}] >> setpagedevice",
            "/reenc { findfont dup length dict begin { 1 index /FID ne { def } { pop pop } ifelse } forall /Encoding ISOLatin1Encoding def currentdict end definefont pop } def",
            "/Helv /Helvetica reenc",
            "/HelvB /Helvetica-Bold reenc",
            "/HelvI /Helvetica-Oblique reenc",
            "/rrect {",
            "  /rr exch def /hh exch def /ww exch def /yy exch def /xx exch def",
            "  newpath",
            "  xx rr add yy moveto",
            "  xx ww add yy xx ww add yy hh sub rr arct",
            "  xx ww add yy hh sub xx yy hh sub rr arct",
            "  xx yy hh sub xx yy rr arct",
            "  xx yy xx rr add yy rr arct",
            "  closepath",
            "} def",
            f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor 0 0 {width} {height} rectfill",
        ]

    def _py(self, y: float) -> float:
        return self.h - y

    def rect(self, x, y, w, h, fill=None, stroke=None, sw=1.0, rx=0.0, dash=None):
        py = self._py(y)
        self.ps.append("gsave")
        if fill:
            r, g, b = hex_to_rgb(fill)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor")
            if rx > 0:
                self.ps.append(f"{x:.2f} {py:.2f} {w:.2f} {h:.2f} {min(rx, w/2, h/2):.2f} rrect fill")
            else:
                self.ps.append(f"{x:.2f} {py - h:.2f} {w:.2f} {h:.2f} rectfill")
        if stroke:
            r, g, b = hex_to_rgb(stroke)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor {sw:.2f} setlinewidth")
            if dash:
                self.ps.append(f"[{dash}] 0 setdash")
            if rx > 0:
                self.ps.append(f"{x:.2f} {py:.2f} {w:.2f} {h:.2f} {min(rx, w/2, h/2):.2f} rrect stroke")
            else:
                self.ps.append(f"{x:.2f} {py - h:.2f} {w:.2f} {h:.2f} rectstroke")
        self.ps.append("grestore")

    def line(self, x1, y1, x2, y2, stroke="#334155", sw=1.0, dash=None):
        r, g, b = hex_to_rgb(stroke)
        self.ps.append("gsave")
        self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor {sw:.2f} setlinewidth")
        if dash:
            self.ps.append(f"[{dash}] 0 setdash")
        self.ps.append(f"newpath {x1:.2f} {self._py(y1):.2f} moveto {x2:.2f} {self._py(y2):.2f} lineto stroke")
        self.ps.append("grestore")

    def polyline(self, pts, stroke="#334155", sw=0.6, close=True, clip_box=None):
        if len(pts) < 2:
            return
        r, g, b = hex_to_rgb(stroke)
        self.ps.append("gsave")
        if clip_box is not None:
            cx, cy, cw, ch = clip_box
            self.ps.append(f"newpath {cx:.2f} {self._py(cy + ch):.2f} {cw:.2f} {ch:.2f} rectclip")
        self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor {sw:.2f} setlinewidth 1 setlinejoin newpath")
        self.ps.append(f"{pts[0][0]:.2f} {self._py(pts[0][1]):.2f} moveto")
        for x, y in pts[1:]:
            self.ps.append(f"{x:.2f} {self._py(y):.2f} lineto")
        if close:
            self.ps.append("closepath")
        self.ps.append("stroke grestore")

    def polygon(self, pts, fill="#0f172a", stroke=None, sw=0.8):
        self.ps.append("gsave")
        if fill:
            r, g, b = hex_to_rgb(fill)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor newpath")
            self.ps.append(f"{pts[0][0]:.2f} {self._py(pts[0][1]):.2f} moveto")
            for x, y in pts[1:]:
                self.ps.append(f"{x:.2f} {self._py(y):.2f} lineto")
            self.ps.append("closepath fill")
        if stroke:
            r, g, b = hex_to_rgb(stroke)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor {sw:.2f} setlinewidth newpath")
            self.ps.append(f"{pts[0][0]:.2f} {self._py(pts[0][1]):.2f} moveto")
            for x, y in pts[1:]:
                self.ps.append(f"{x:.2f} {self._py(y):.2f} lineto")
            self.ps.append("closepath stroke")
        self.ps.append("grestore")

    def circle(self, cx, cy, rad, fill="#ffffff", stroke="#0f172a", sw=1.0):
        self.ps.append("gsave")
        if fill:
            r, g, b = hex_to_rgb(fill)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor newpath {cx:.2f} {self._py(cy):.2f} {rad:.2f} 0 360 arc fill")
        if stroke:
            r, g, b = hex_to_rgb(stroke)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor {sw:.2f} setlinewidth newpath {cx:.2f} {self._py(cy):.2f} {rad:.2f} 0 360 arc stroke")
        self.ps.append("grestore")

    def text(self, x, y, txt, size=10.0, color="#0f172a", anchor="start", bold=False, italic=False):
        font = "HelvB" if bold else ("HelvI" if italic else "Helv")
        r, g, b = hex_to_rgb(color)
        esc = ps_escape(str(txt))
        py = self._py(y)
        self.ps.append(f"gsave {r:.3f} {g:.3f} {b:.3f} setrgbcolor /{font} findfont {size:.2f} scalefont setfont")
        if anchor == "middle":
            self.ps.append(f"({esc}) dup stringwidth pop 2 div {x:.2f} exch sub {py:.2f} moveto show")
        elif anchor == "end":
            self.ps.append(f"({esc}) dup stringwidth pop {x:.2f} exch sub {py:.2f} moveto show")
        else:
            self.ps.append(f"{x:.2f} {py:.2f} moveto ({esc}) show")
        self.ps.append("grestore")

    def draw_rgb_image(self, x, y, disp_w, disp_h, img_w, img_h, rgb_bytes: bytes):
        """Embed compressed RGB raster inside rectangle (x, y, disp_w, disp_h) with top-left origin."""
        compressed = zlib.compress(rgb_bytes, level=6)
        a85 = base64.a85encode(compressed, adobe=True, wrapcol=76).decode("ascii")
        # PostScript /ASCII85Decode expects no leading '<~', only trailing '~>'
        if a85.startswith("<~"):
            a85 = a85[2:]
        py_bottom = self._py(y + disp_h)
        self.ps.append("gsave")
        self.ps.append(f"{x:.2f} {py_bottom:.2f} translate")
        self.ps.append(f"{disp_w:.2f} {disp_h:.2f} scale")
        self.ps.append("/DeviceRGB setcolorspace")
        self.ps.append("<<")
        self.ps.append("  /ImageType 1")
        self.ps.append(f"  /Width {img_w}")
        self.ps.append(f"  /Height {img_h}")
        self.ps.append("  /BitsPerComponent 8")
        self.ps.append("  /Decode [0 1 0 1 0 1]")
        self.ps.append(f"  /ImageMatrix [{img_w} 0 0 {-img_h} 0 {img_h}]")
        self.ps.append("  /DataSource currentfile /ASCII85Decode filter /FlateDecode filter")
        self.ps.append(">> image")
        self.ps.append(a85)
        self.ps.append("grestore")

    def save_png(self, png_path: Path, dpi: int = 220):
        ps_content = "\n".join(self.ps + ["showpage", "%%EOF"])
        with tempfile.NamedTemporaryFile("w", suffix=".ps", delete=False, encoding="latin1") as tf:
            tf.write(ps_content)
            ps_tmp = Path(tf.name)
        try:
            cmd = [
                "gs", "-q", "-dNOPAUSE", "-dBATCH",
                "-sDEVICE=png16m",
                f"-r{dpi}",
                "-dTextAlphaBits=4",
                "-dGraphicsAlphaBits=4",
                f"-dDEVICEWIDTHPOINTS={self.w}",
                f"-dDEVICEHEIGHTPOINTS={self.h}",
                "-dFIXEDMEDIA",
                f"-sOutputFile={png_path}",
                str(ps_tmp),
            ]
            subprocess.run(cmd, check=True)
        finally:
            ps_tmp.unlink(missing_ok=True)


# ---------------------------------------------------------------------------
# Cartographic Map Elements (North Arrow, Metric Scale Bar, Legends)
# ---------------------------------------------------------------------------
def draw_north_arrow(c: CartoCanvas, cx: float, cy: float, size: float = 16.0):
    c.rect(cx - 13, cy - 17, 26, 36, fill="#ffffff", stroke="#cbd5e1", sw=0.7, rx=3)
    c.text(cx, cy - 6, "N", size=8.5, bold=True, color="#0f172a", anchor="middle")
    # Two-tone compass arrowhead
    top = (cx, cy - 3)
    left = (cx - size * 0.34, cy + size * 0.80)
    mid = (cx, cy + size * 0.52)
    right = (cx + size * 0.34, cy + size * 0.80)
    c.polygon([top, left, mid], fill="#0f172a", stroke="#0f172a", sw=0.6)
    c.polygon([top, right, mid], fill="#ffffff", stroke="#0f172a", sw=0.6)


def draw_scale_bar(c: CartoCanvas, x: float, y: float, km_len: float, km_per_px: float):
    bar_w = km_len / km_per_px
    c.rect(x - 8, y - 15, bar_w + 28, 25, fill="#ffffff", stroke="#cbd5e1", sw=0.7, rx=3)
    c.rect(x, y - 2, bar_w / 2.0, 5.5, fill="#0f172a", stroke="#0f172a", sw=0.6)
    c.rect(x + bar_w / 2.0, y - 2, bar_w / 2.0, 5.5, fill="#ffffff", stroke="#0f172a", sw=0.6)
    c.text(x, y - 5, "0", size=7.8, color="#1e293b", anchor="middle")
    c.text(x + bar_w / 2.0, y - 5, f"{km_len/2:.0f}", size=7.8, color="#1e293b", anchor="middle")
    c.text(x + bar_w, y - 5, f"{km_len:.0f} km", size=7.8, bold=True, color="#0f172a", anchor="middle")


def interpolate_palette(palette_hex: list[str], t: float) -> str:
    t = max(0.0, min(1.0, t))
    n = len(palette_hex) - 1
    pos = t * n
    i = min(int(pos), n - 1)
    frac = pos - i
    r1, g1, b1 = hex_to_rgb(palette_hex[i])
    r2, g2, b2 = hex_to_rgb(palette_hex[i + 1])
    r = int(round((r1 + frac * (r2 - r1)) * 255))
    g = int(round((g1 + frac * (g2 - g1)) * 255))
    b = int(round((b1 + frac * (b2 - b1)) * 255))
    return f"#{r:02x}{g:02x}{b:02x}"


def draw_pchz_legend_vertical(c: CartoCanvas, x: float, y: float, w: float, top_basins: list[dict], basin_lvl: str):
    c.rect(x, y, w, 174, fill="#ffffff", stroke="#cbd5e1", sw=0.9, rx=5)
    c.text(x + 10, y + 18, "PCHZ Hazard Classes", size=9.8, bold=True, color="#0f172a")
    items = [
        ("#f1f5f9", "#94a3b8", "C0: Low / Background"),
        ("#f59e0b", "#b45309", "C1: Isolated Landslide"),
        ("#3b82f6", "#1d4ed8", "C2: Isolated Flood"),
        ("#9333ea", "#6b21a8", "C3: Direct Interface (<=90 m)"),
        ("#dc2626", "#991b1b", "C4: Coupled Cascading"),
    ]
    for idx, (fill, st, lbl) in enumerate(items):
        yy = y + 29 + idx * 21
        c.rect(x + 10, yy, 13, 12, fill=fill, stroke=st, sw=0.7, rx=2)
        c.text(x + 28, yy + 9.5, lbl, size=8.6, color="#1e293b")
    c.line(x + 10, y + 138, x + w - 10, y + 138, stroke="#e2e8f0", sw=0.8)
    c.rect(x + 10, y + 145, 13, 10, fill="#ffffff", stroke="#0f172a", sw=1.5)
    c.text(x + 28, y + 153, f"Top-5 {basin_lvl} Hotspots (#1-#5)", size=8.4, bold=True, color="#0f172a")
    c.line(x + 10, y + 164, x + 23, y + 164, stroke="#64748b", sw=0.7)
    c.text(x + 28, y + 167, f"All {basin_lvl} sub-basin divides", size=8.2, color="#475569")

    # Compact Top-5 sub-basin hotspot ranking card below legend
    ty = y + 184
    c.rect(x, ty, w, 132, fill="#ffffff", stroke="#cbd5e1", sw=0.9, rx=5)
    c.text(x + 10, ty + 17, "Top-5 Ranked Sub-Basins (C3+C4)", size=9.2, bold=True, color="#0f172a")
    c.line(x + 8, ty + 23, x + w - 8, ty + 23, stroke="#cbd5e1", sw=0.7)
    for rank, b in enumerate(top_basins[:5], start=1):
        ry = ty + 38 + (rank - 1) * 18.5
        c.circle(x + 17, ry - 3, 6.8, fill="#0f172a", stroke="#0f172a", sw=0.5)
        c.text(x + 17, ry, str(rank), size=7.8, bold=True, color="#ffffff", anchor="middle")
        c.text(x + 29, ry, b["id"], size=8.3, bold=True, color="#1e293b")
        c.text(x + w - 10, ry, f"{b['c34']:.2f} km\u00b2", size=8.3, color="#b91c1c", bold=True, anchor="end")


def draw_chpi_legend_vertical(c: CartoCanvas, x: float, y: float, w: float, scale_note: str, basins: list[dict]):
    CHPI_PAL = ["#ffffcc", "#fed976", "#fd8d3c", "#e31a1c", "#800026"]
    c.rect(x, y, w, 214, fill="#ffffff", stroke="#cbd5e1", sw=0.9, rx=5)
    c.text(x + 10, y + 18, "CHPI Index (0 - 1)", size=9.8, bold=True, color="#0f172a")
    c.text(x + 10, y + 31, "Display stretch: 0.15 - 0.85", size=8.1, color="#475569")

    # Smooth vertical gradient bar (top = 0.85 high, bottom = 0.15 low)
    bx, by, bw, bh = x + 16, y + 40, 20, 128
    steps = 64
    sh = bh / steps
    for i in range(steps):
        t = 1.0 - (i / (steps - 1))
        col = interpolate_palette(CHPI_PAL, t)
        c.rect(bx, by + i * sh, bw, sh + 0.5, fill=col)
    c.rect(bx, by, bw, bh, fill=None, stroke="#475569", sw=0.8)

    ticks = [
        (0.0, "0.85+ (Very High)"),
        (0.25, "0.68  (High)"),
        (0.50, "0.50  (Moderate)"),
        (0.75, "0.33  (Low-Mod.)"),
        (1.0, "0.15  (Low)"),
    ]
    for frac, lbl in ticks:
        ty = by + frac * bh
        c.line(bx + bw, ty, bx + bw + 4, ty, stroke="#475569", sw=0.8)
        c.text(bx + bw + 8, ty + 3, lbl, size=8.3, color="#1e293b")

    c.line(x + 10, y + 178, x + w - 10, y + 178, stroke="#e2e8f0", sw=0.8)
    c.text(x + 10, y + 192, "0.20 R + 0.30 S_RF +", size=7.9, color="#475569")
    c.text(x + 10, y + 205, f"0.25 C_norm + 0.25 F_prox ({scale_note})", size=7.9, color="#475569")

    # Matching summary card below CHPI legend
    tot_area = sum(b["sub_area"] for b in basins)
    w_mean_chpi = sum(b["chpi"] * b["sub_area"] for b in basins) / max(tot_area, 1.0)
    max_b = max(basins, key=lambda b: b["chpi"])
    sy2 = y + 224
    c.rect(x, sy2, w, 92, fill="#ffffff", stroke="#cbd5e1", sw=0.9, rx=5)
    c.text(x + 10, sy2 + 17, "Regional CHPI Summary", size=9.2, bold=True, color="#0f172a")
    c.line(x + 8, sy2 + 23, x + w - 8, sy2 + 23, stroke="#cbd5e1", sw=0.7)
    rows_s = [
        ("Domain Area:", f"{tot_area:,.1f} km\u00b2"),
        ("Sub-Basins:", f"n = {len(basins)}"),
        ("Area-Wtd. Mean:", f"{w_mean_chpi:.3f}"),
        ("Peak Sub-Basin:", f"{max_b['chpi']:.3f}"),
    ]
    for i, (k, v) in enumerate(rows_s):
        ry = sy2 + 37 + i * 15.5
        c.text(x + 10, ry, k, size=8.2, color="#475569")
        c.text(x + w - 10, ry, v, size=8.2, bold=True, color="#0f172a", anchor="end")


# ---------------------------------------------------------------------------
# Generic Framed Map Panel Drawer
# ---------------------------------------------------------------------------
def draw_framed_map_panel(
    c: CartoCanvas,
    px: float,
    py: float,
    pw: float,
    ph: float,
    title: str,
    subtitle: str,
    img_w: int,
    img_h: int,
    rgb_bytes: bytes,
    bounds: tuple[float, float, float, float],
    basins: list[dict],
    lon_ticks: list[float],
    lat_ticks: list[float],
    scale_km: float,
    mode: str,  # "PCHZ" or "CHPI"
    basin_lvl: str,
    scale_note: str,
    highlight_hotspots: bool = True,
):
    c.rect(px, py, pw, ph, fill="#fafafa", stroke="#cbd5e1", sw=1.2, rx=7)
    c.text(px + 14, py + 22, title, size=11.4, bold=True, color="#0f172a")
    c.text(px + 14, py + 36, subtitle, size=8.8, color="#475569")

    # Right sidebar width inside panel for crisp legend + hotspot ranking
    side_w = 186.0
    side_gap = 12.0
    avail_w = pw - 56.0 - side_w - side_gap - 12.0
    avail_h = ph - 48.0 - 28.0

    # Fit raster preserving exact native lon/lat aspect ratio (adjusted by cos(lat)!)
    lon_min, lat_min, lon_max, lat_max = bounds
    mid_lat = 0.5 * (lat_min + lat_max)
    geo_aspect = ((lon_max - lon_min) * math.cos(math.radians(mid_lat))) / (lat_max - lat_min)
    if avail_w / avail_h > geo_aspect:
        mh = avail_h
        mw = mh * geo_aspect
    else:
        mw = avail_w
        mh = mw / geo_aspect

    mx = px + 52.0 + (avail_w - mw) / 2.0
    my = py + 46.0 + (avail_h - mh) / 2.0

    def ll_to_xy(lon: float, lat: float) -> tuple[float, float]:
        ux = (lon - lon_min) / (lon_max - lon_min)
        vy = (lat_max - lat) / (lat_max - lat_min)
        return mx + ux * mw, my + vy * mh

    # Map canvas background + raster
    c.rect(mx, my, mw, mh, fill="#ffffff", stroke=None)
    c.draw_rgb_image(mx, my, mw, mh, img_w, img_h, rgb_bytes)

    # Subtle graticule lines + outer ticks & labels
    for lon in lon_ticks:
        if lon_min <= lon <= lon_max:
            gx, _ = ll_to_xy(lon, lat_min)
            c.line(gx, my, gx, my + mh, stroke="#cbd5e1", sw=0.45, dash="2 2")
            c.line(gx, my + mh, gx, my + mh + 4, stroke="#334155", sw=0.8)
            c.text(gx, my + mh + 14, f"{lon:.1f}\u00b0E", size=8.2, color="#334155", anchor="middle")
    for lat in lat_ticks:
        if lat_min <= lat <= lat_max:
            _, gy = ll_to_xy(lon_min, lat)
            c.line(mx, gy, mx + mw, gy, stroke="#cbd5e1", sw=0.45, dash="2 2")
            c.line(mx - 4, gy, mx, gy, stroke="#334155", sw=0.8)
            c.text(mx - 7, gy + 3, f"{lat:.1f}\u00b0N", size=8.2, color="#334155", anchor="end")

    # HydroBASINS boundaries
    clip_box = (mx, my, mw, mh)
    for b in basins:
        for ring in b["rings"]:
            pts = [ll_to_xy(pt[0], pt[1]) for pt in ring]
            c.polyline(pts, stroke="#475569", sw=0.45, close=True, clip_box=clip_box)

    # Highlight Top-5 hotspot sub-basins + numbered badges on PCHZ panels
    if highlight_hotspots:
        for rank, b in enumerate(basins[:5], start=1):
            for ring in b["rings"]:
                pts = [ll_to_xy(pt[0], pt[1]) for pt in ring]
                c.polyline(pts, stroke="#0f172a", sw=1.45, close=True, clip_box=clip_box)
        for rank, b in enumerate(basins[:5], start=1):
            bx_c, by_c = ll_to_xy(b["cx"], b["cy"])
            c.circle(bx_c, by_c, 7.2, fill="#0f172a", stroke="#ffffff", sw=1.1)
            c.text(bx_c, by_c + 2.8, str(rank), size=8.0, bold=True, color="#ffffff", anchor="middle")

    # Crisp neatline map border
    c.rect(mx, my, mw, mh, fill=None, stroke="#0f172a", sw=1.1)

    # North arrow (top-right inside map) & metric scale bar (bottom-left inside map)
    draw_north_arrow(c, mx + mw - 18, my + 22, size=14.0)
    km_span_x = (lon_max - lon_min) * 111.32 * math.cos(math.radians(mid_lat))
    km_per_px = km_span_x / mw
    draw_scale_bar(c, mx + 12, my + mh - 14, scale_km, km_per_px)

    # Right sidebar legend
    sx = px + pw - side_w - 10.0
    sy = py + 48.0
    if mode == "PCHZ":
        draw_pchz_legend_vertical(c, sx, sy, side_w, basins, basin_lvl)
    else:
        draw_chpi_legend_vertical(c, sx, sy, side_w, scale_note, basins)


def main():
    print("Decoding v2 GeoTIFFs via libtiff.so.6...")
    mys_pchz_raw = read_geotiff_rgba(GEE_OUT / "Map_PCHZ_RGB_v2_MYS_HULU_LANGAT_2021.tif")
    mys_chpi_raw = read_geotiff_rgba(GEE_OUT / "Map_CHPI_RGB_v2_MYS_HULU_LANGAT_2021.tif")
    bgd_pchz_raw = read_geotiff_rgba(GEE_OUT / "Map_PCHZ_RGB_v2_BGD_CHA_2017.tif")
    bgd_chpi_raw = read_geotiff_rgba(GEE_OUT / "Map_CHPI_RGB_v2_BGD_CHA_2017.tif")

    # 2x priority-aware downsampling for PCHZ & clean box-average for CHPI (keeps crisp detail + compact PS)
    print("Preparing priority-preserving PCHZ and clean CHPI rasters...")
    mys_pchz = downsample_pchz_priority(mys_pchz_raw[0], mys_pchz_raw[1], mys_pchz_raw[3], factor=2)
    mys_chpi = downsample_chpi_clean(mys_chpi_raw[0], mys_chpi_raw[1], mys_chpi_raw[3], factor=2)
    bgd_pchz = downsample_pchz_priority(bgd_pchz_raw[0], bgd_pchz_raw[1], bgd_pchz_raw[3], factor=3)
    bgd_chpi = downsample_chpi_clean(bgd_chpi_raw[0], bgd_chpi_raw[1], bgd_chpi_raw[3], factor=3)

    mys_basins = load_subbasins(GEE_OUT / "Stage5_SubBasin_Hotspots_v2_MYS_HULU_LANGAT_2021.csv")
    bgd_basins = load_subbasins(GEE_OUT / "Stage5_SubBasin_Hotspots_v2_BGD_CHA_2017.csv")

    # -----------------------------------------------------------------------
    # 1. Composite 4-Panel Manuscript Figure (1260 x 1060 -> fits cleanly on 1 page)
    # -----------------------------------------------------------------------
    W, H = 1260, 1060
    c = CartoCanvas(W, H)
    c.text(
        W / 2,
        28,
        "Spatial Cascading-Hazard Zonation (PCHZ) & Cascading-Hazard Potential Index (CHPI) Maps (v2 Tuned)",
        size=15.5,
        bold=True,
        anchor="middle",
    )
    c.text(
        W / 2,
        46,
        "Locally calibrated GEE outputs overlaid with HydroBASINS divides and top-5 ranked coupled cascading-hazard sub-basins (#1-#5)",
        size=10.5,
        color="#475569",
        anchor="middle",
    )

    # Row 1: Malaysia (Hulu Langat / Langat River Basin)
    draw_framed_map_panel(
        c, 22, 62, 600, 444,
        "(a) Malaysia (Hulu Langat): 5-Class PCHZ (30 m)",
        "TD 29W (Dec 2021) | 21 HydroBASINS L10 sub-basins | Top 5 = 73.8% of C3+C4",
        mys_pchz[0], mys_pchz[1], mys_pchz[2], mys_pchz_raw[2],
        mys_basins, [101.6, 101.8, 102.0], [2.8, 3.0, 3.2, 3.4],
        scale_km=20, mode="PCHZ", basin_lvl="L10", scale_note="30 m", highlight_hotspots=True,
    )
    draw_framed_map_panel(
        c, 638, 62, 600, 444,
        "(b) Malaysia (Hulu Langat): Continuous CHPI (30 m)",
        "Composite rainfall, RF susceptibility, drainage connectivity & flood proximity",
        mys_chpi[0], mys_chpi[1], mys_chpi[2], mys_chpi_raw[2],
        mys_basins, [101.6, 101.8, 102.0], [2.8, 3.0, 3.2, 3.4],
        scale_km=20, mode="CHPI", basin_lvl="L10", scale_note="30 m", highlight_hotspots=False,
    )

    # Row 2: Bangladesh (CHA Corridor)
    draw_framed_map_panel(
        c, 22, 520, 600, 522,
        "(c) Bangladesh (CHA Corridor): 5-Class PCHZ (60 m)",
        "Jun 2017 Monsoon | 72 HydroBASINS L9 sub-basins | Top 5 = 31.0% of C3+C4",
        bgd_pchz[0], bgd_pchz[1], bgd_pchz[2], bgd_pchz_raw[2],
        bgd_basins, [91.4, 91.8, 92.2, 92.6], [21.5, 22.0, 22.5, 23.0, 23.5],
        scale_km=50, mode="PCHZ", basin_lvl="L9", scale_note="60 m", highlight_hotspots=True,
    )
    draw_framed_map_panel(
        c, 638, 520, 600, 522,
        "(d) Bangladesh (CHA Corridor): Continuous CHPI (60 m)",
        "Composite rainfall, RF susceptibility, drainage connectivity & flood proximity",
        bgd_chpi[0], bgd_chpi[1], bgd_chpi[2], bgd_chpi_raw[2],
        bgd_basins, [91.4, 91.8, 92.2, 92.6], [21.5, 22.0, 22.5, 23.0, 23.5],
        scale_km=50, mode="CHPI", basin_lvl="L9", scale_note="60 m", highlight_hotspots=False,
    )

    out_comp = FIG_DIR / "fig6_spatial_hazard_maps.png"
    c.save_png(out_comp, dpi=220)
    print(f"Saved composite figure: {out_comp} ({out_comp.stat().st_size / 1024:.1f} KB)")

    # -----------------------------------------------------------------------
    # 2. Individual Standalone Framed Maps (for slide decks / supplementary info)
    # -----------------------------------------------------------------------
    singles = [
        (
            "fig6a_mys_pchz_map.png", 680, 510,
            "Malaysia (Hulu Langat): Potential Cascading-Hazard Zonation (PCHZ)",
            "TD 29W (Dec 2021) | 30 m v2 Tuned | HydroBASINS L10 & Top-5 Hotspots",
            mys_pchz, mys_pchz_raw[2], mys_basins, [101.6, 101.8, 102.0], [2.8, 3.0, 3.2, 3.4],
            20, "PCHZ", "L10", "30 m", True,
        ),
        (
            "fig6b_mys_chpi_map.png", 680, 510,
            "Malaysia (Hulu Langat): Cascading-Hazard Potential Index (CHPI)",
            "TD 29W (Dec 2021) | 30 m v2 Tuned | HydroBASINS L10 Sub-Basins",
            mys_chpi, mys_chpi_raw[2], mys_basins, [101.6, 101.8, 102.0], [2.8, 3.0, 3.2, 3.4],
            20, "CHPI", "L10", "30 m", False,
        ),
        (
            "fig6c_bgd_pchz_map.png", 680, 590,
            "Bangladesh (CHA Corridor): Potential Cascading-Hazard Zonation (PCHZ)",
            "Jun 2017 Monsoon | 60 m v2 Tuned | HydroBASINS L9 & Top-5 Hotspots",
            bgd_pchz, bgd_pchz_raw[2], bgd_basins, [91.4, 91.8, 92.2, 92.6], [21.5, 22.0, 22.5, 23.0, 23.5],
            50, "PCHZ", "L9", "60 m", True,
        ),
        (
            "fig6d_bgd_chpi_map.png", 680, 590,
            "Bangladesh (CHA Corridor): Cascading-Hazard Potential Index (CHPI)",
            "Jun 2017 Monsoon | 60 m v2 Tuned | HydroBASINS L9 Sub-Basins",
            bgd_chpi, bgd_chpi_raw[2], bgd_basins, [91.4, 91.8, 92.2, 92.6], [21.5, 22.0, 22.5, 23.0, 23.5],
            50, "CHPI", "L9", "60 m", False,
        ),
    ]
    for fname, sw, sh, ttl, sub, rast, bnds, bsns, lons, lats, skm, md, blvl, snote, hi in singles:
        sc = CartoCanvas(sw, sh)
        draw_framed_map_panel(
            sc, 14, 14, sw - 28, sh - 28, ttl, sub,
            rast[0], rast[1], rast[2], bnds, bsns, lons, lats,
            skm, md, blvl, snote, hi,
        )
        out_p = IND_DIR / fname
        sc.save_png(out_p, dpi=220)
        print(f"Saved individual map: {out_p} ({out_p.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
