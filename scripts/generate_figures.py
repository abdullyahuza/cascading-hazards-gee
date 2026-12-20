#!/usr/bin/env python3
"""
Dual-backend (SVG + Ghostscript 220-DPI PNG) publication figure generator.
Generates:
  Composite figures (SVG + PNG in ./figures/):
    - fig1_comparative_gee_framework.{svg,png}
    - fig2_local_data_screening.{svg,png}
    - fig3_gee_comparative_results.{svg,png}
    - fig4_calibration_ablation_v1_v2.{svg,png}

  Individual standalone charts (PNG in ./figures/individual/):
    - fig2a_bgd_cha_spatial_map.png
    - fig2b_bgd_cha_by_district.png
    - fig2c_bgd_cha_failure_types.png
    - fig2d_mys_study_area_screening.png
    - fig3a_rainfall_drivers.png
    - fig3b_susceptibility_auc.png
    - fig3c_pchz_hazard_area.png
    - fig3d_landslide_capture_enrichment.png
    - fig4a_ablation_flood_area.png
    - fig4b_ablation_validation_metrics.png
"""

import csv
import html
import json
import math
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PROC = ROOT / "processed"
GEE_OUT = ROOT / "cascading-hazards"
FIG_DIR = ROOT / "figures"
IND_DIR = FIG_DIR / "individual"
FIG_DIR.mkdir(parents=True, exist_ok=True)
IND_DIR.mkdir(parents=True, exist_ok=True)


def hex_to_rgb(h: str) -> tuple[float, float, float]:
    h = h.lstrip("#")
    return tuple(int(h[i : i + 2], 16) / 255.0 for i in (0, 2, 4))


def ps_escape(text: str) -> str:
    """Encode UTF-8 text to ISOLatin1 PostScript literal string with safe ASCII fallbacks."""
    repl = {
        "\u2013": "-",   # en-dash
        "\u2014": "--",  # em-dash
        "\u2264": "<=",  # <=
        "\u2265": ">=",  # >=
        "\u0394": "d",   # Delta fallback if needed
        "\u03c3": "s",
        "\u2070": "0",
        "\u2022": "\xb7",  # middle dot in ISOLatin1
        "\u00b0": "\xb0",  # degree
        "\u00b2": "\xb2",  # superscript 2
        "\u00d7": "\xd7",  # multiplication sign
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


class DualCanvas:
    """Renders identical geometry to SVG and PostScript Level 2 (converted to PNG via Ghostscript)."""

    def __init__(self, width: int, height: int, bg: str = "#ffffff"):
        self.w = width
        self.h = height
        self.svg = [
            f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
            f'<rect width="{width}" height="{height}" fill="{bg}"/>',
        ]
        # PostScript uses bottom-left origin -> transform y -> H - y
        r, g, b = hex_to_rgb(bg)
        self.ps = [
            "%!PS-Adobe-3.0",
            f"%%BoundingBox: 0 0 {width} {height}",
            f"<< /PageSize [{width} {height}] >> setpagedevice",
            # Re-encode standard Helvetica family to ISOLatin1Encoding for °, ², ×, ·
            "/reenc { findfont dup length dict begin { 1 index /FID ne { def } { pop pop } ifelse } forall /Encoding ISOLatin1Encoding def currentdict end definefont pop } def",
            "/Helv /Helvetica reenc",
            "/HelvB /Helvetica-Bold reenc",
            "/HelvI /Helvetica-Oblique reenc",
            "/HelvBI /Helvetica-BoldOblique reenc",
            # Rounded rect helper: x y_top w h rx rrect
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

    def rect(self, x, y, w, h, fill=None, stroke=None, sw=1.0, rx=0.0, fill_opacity=1.0, dash=None):
        attrs = [f'x="{x:.2f}"', f'y="{y:.2f}"', f'width="{w:.2f}"', f'height="{h:.2f}"']
        if rx > 0:
            attrs.append(f'rx="{rx:.1f}"')
        if fill:
            attrs.append(f'fill="{fill}"')
            if fill_opacity < 1.0:
                attrs.append(f'fill-opacity="{fill_opacity:.2f}"')
        else:
            attrs.append('fill="none"')
        if stroke:
            attrs.append(f'stroke="{stroke}" stroke-width="{sw:.2f}"')
        if dash:
            attrs.append(f'stroke-dasharray="{dash}"')
        self.svg.append(f"<rect {' '.join(attrs)}/>")

        # PostScript (blend fill_opacity toward white cleanly since PS2 lacks native alpha)
        py = self._py(y)
        self.ps.append("gsave")
        if fill:
            r, g, b = hex_to_rgb(fill)
            if fill_opacity < 1.0:
                r = 1.0 - fill_opacity * (1.0 - r)
                g = 1.0 - fill_opacity * (1.0 - g)
                b = 1.0 - fill_opacity * (1.0 - b)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor")
            if rx > 0:
                self.ps.append(f"{x:.2f} {py:.2f} {w:.2f} {h:.2f} {min(rx, w/2, h/2):.2f} rrect fill")
            else:
                self.ps.append(f"{x:.2f} {py - h:.2f} {w:.2f} {h:.2f} rectfill")
        if stroke:
            r, g, b = hex_to_rgb(stroke)
            self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor {sw:.2f} setlinewidth")
            if dash:
                d_nums = " ".join(dash.replace(",", " ").split())
                self.ps.append(f"[{d_nums}] 0 setdash")
            if rx > 0:
                self.ps.append(f"{x:.2f} {py:.2f} {w:.2f} {h:.2f} {min(rx, w/2, h/2):.2f} rrect stroke")
            else:
                self.ps.append(f"{x:.2f} {py - h:.2f} {w:.2f} {h:.2f} rectstroke")
        self.ps.append("grestore")

    def line(self, x1, y1, x2, y2, stroke="#334155", sw=1.0, dash=None):
        extra = f' stroke-dasharray="{dash}"' if dash else ""
        self.svg.append(
            f'<line x1="{x1:.2f}" y1="{y1:.2f}" x2="{x2:.2f}" y2="{y2:.2f}" stroke="{stroke}" stroke-width="{sw:.2f}"{extra}/>'
        )
        r, g, b = hex_to_rgb(stroke)
        self.ps.append("gsave")
        self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor {sw:.2f} setlinewidth")
        if dash:
            d_nums = " ".join(dash.replace(",", " ").split())
            self.ps.append(f"[{d_nums}] 0 setdash")
        self.ps.append(f"newpath {x1:.2f} {self._py(y1):.2f} moveto {x2:.2f} {self._py(y2):.2f} lineto stroke")
        self.ps.append("grestore")

    def arrow(self, x1, y1, x2, y2, stroke="#334155", sw=1.7, head=7.0):
        dx, dy = x2 - x1, y2 - y1
        L = math.hypot(dx, dy) or 1.0
        ux, uy = dx / L, dy / L
        # shorten shaft slightly so arrowhead tip lands cleanly at (x2, y2)
        sx, sy = x2 - ux * (head * 0.75), y2 - uy * (head * 0.75)
        self.line(x1, y1, sx, sy, stroke=stroke, sw=sw)
        px, py = -uy, ux
        bx, by = x2 - ux * head, y2 - uy * head
        p1 = (x2, y2)
        p2 = (bx + px * (head * 0.45), by + py * (head * 0.45))
        p3 = (bx - px * (head * 0.45), by - py * (head * 0.45))
        self.polygon([p1, p2, p3], fill=stroke)

    def polygon(self, pts, fill="#334155", stroke=None, sw=1.0):
        pts_str = " ".join(f"{x:.2f},{y:.2f}" for x, y in pts)
        st = f' stroke="{stroke}" stroke-width="{sw:.2f}"' if stroke else ""
        self.svg.append(f'<polygon points="{pts_str}" fill="{fill}"{st}/>')
        self.ps.append("gsave")
        r, g, b = hex_to_rgb(fill)
        self.ps.append(f"{r:.3f} {g:.3f} {b:.3f} setrgbcolor newpath")
        for idx, (x, y) in enumerate(pts):
            cmd = "moveto" if idx == 0 else "lineto"
            self.ps.append(f"{x:.2f} {self._py(y):.2f} {cmd}")
        self.ps.append("closepath fill grestore")

    def circle(self, cx, cy, rad, fill="#dc2626", fill_opacity=1.0, stroke=None, sw=0.8):
        st = f' stroke="{stroke}" stroke-width="{sw:.2f}"' if stroke else ""
        op = f' fill-opacity="{fill_opacity:.2f}"' if fill_opacity < 1.0 else ""
        self.svg.append(f'<circle cx="{cx:.2f}" cy="{cy:.2f}" r="{rad:.2f}" fill="{fill}"{op}{st}/>')
        r, g, b = hex_to_rgb(fill)
        if fill_opacity < 1.0:
            r = 1.0 - fill_opacity * (1.0 - r)
            g = 1.0 - fill_opacity * (1.0 - g)
            b = 1.0 - fill_opacity * (1.0 - b)
        self.ps.append(f"gsave {r:.3f} {g:.3f} {b:.3f} setrgbcolor newpath {cx:.2f} {self._py(cy):.2f} {rad:.2f} 0 360 arc fill grestore")

    def text(self, x, y, txt, size=11.0, color="#0f172a", anchor="start", bold=False, italic=False):
        txt = str(txt)
        fw = ' font-weight="700"' if bold else ""
        fs = ' font-style="italic"' if italic else ""
        ta = f' text-anchor="{anchor}"' if anchor != "start" else ""
        self.svg.append(
            f'<text x="{x:.2f}" y="{y:.2f}" font-family="Helvetica, Arial, DejaVu Sans, sans-serif" '
            f'font-size="{size:.1f}" fill="{color}"{fw}{fs}{ta}>{html.escape(txt)}</text>'
        )
        font = "HelvBI" if (bold and italic) else ("HelvB" if bold else ("HelvI" if italic else "Helv"))
        r, g, b = hex_to_rgb(color)
        esc_ps = ps_escape(txt)
        py = self._py(y)
        self.ps.append(f"gsave {r:.3f} {g:.3f} {b:.3f} setrgbcolor /{font} findfont {size:.2f} scalefont setfont")
        if anchor == "middle":
            self.ps.append(f"({esc_ps}) dup stringwidth pop 2 div {x:.2f} exch sub {py:.2f} moveto show")
        elif anchor == "end":
            self.ps.append(f"({esc_ps}) dup stringwidth pop {x:.2f} exch sub {py:.2f} moveto show")
        else:
            self.ps.append(f"{x:.2f} {py:.2f} moveto ({esc_ps}) show")
        self.ps.append("grestore")

    def save(self, svg_path: Path | None, png_path: Path | None, dpi: int = 220):
        if svg_path is not None:
            svg_path.write_text("\n".join(self.svg + ["</svg>"]), encoding="utf-8")
        if png_path is not None:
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


def load_stage6_csv(path: Path) -> dict[tuple[str, str], dict]:
    out = {}
    with open(path, encoding="utf-8-sig") as f:
        for row in csv.DictReader(f):
            out[(row["country"].strip(), row["mode"].strip())] = row
    return out


# ===========================================================================
# FIGURE 1: Comparative GEE Framework Architecture (spacious, zero overflow)
# ===========================================================================
def build_fig1():
    W, H = 1240, 810
    c = DualCanvas(W, H)

    c.text(W / 2, 34, "Comparative Google Earth Engine (GEE) Framework for Rainfall-Induced Landslides & Cascading Floods",
           size=17.5, bold=True, anchor="middle")
    c.text(W / 2, 55, "Malaysia (Hulu Langat / Langat Basin, Dec 2021) vs. Bangladesh (Chattogram-Rangamati-Bandarban CHA Corridor, Jun 2017)",
           size=11.5, color="#475569", anchor="middle")

    # Column geometry (generous widths + gaps)
    L_X, L_W = 28, 336
    C_X, C_W = 408, 424
    R_X, R_W = 876, 336

    # Column headers
    c.rect(L_X, 74, L_W, 30, fill="#e0f2fe", stroke="#0284c7", sw=1.1, rx=5)
    c.text(L_X + L_W / 2, 94, "Open Earth-Observation Inputs (GEE + Local)", size=11.5, bold=True, color="#0369a1", anchor="middle")
    c.rect(C_X, 74, C_W, 30, fill="#fef3c7", stroke="#d97706", sw=1.1, rx=5)
    c.text(C_X + C_W / 2, 94, "Comparative GEE Pipeline (Stages 1-6)", size=11.5, bold=True, color="#92400e", anchor="middle")
    c.rect(R_X, 74, R_W, 30, fill="#dcfce7", stroke="#16a34a", sw=1.1, rx=5)
    c.text(R_X + R_W / 2, 94, "Outputs, Validation & Research Objectives", size=11.5, bold=True, color="#15803d", anchor="middle")

    stages = [
        (
            "Stage 1: Rainfall Conditioning",
            ["CHIRPS Daily (0.05 deg) &", "GPM IMERG v07 (30-min, 0.1 deg)"],
            ["Event total, peak 24h/72h intensity,", "7/14/30-day antecedent rain & R_norm"],
            ["Rainfall intensity & antecedent", "conditioning layers + basin stats"],
            "RO1  |  Transferable As-Is",
            "#0ea5e9",
        ),
        (
            "Stage 2: Landslide Susceptibility",
            ["Copernicus GLO-30 DEM, Sentinel-2", "NDVI/NDMI, ESA WorldCover, Inv."],
            ["Tier A: Slope-gated SPI MCI baseline;", "Tier B: Random Forest + 70/30 AUC-ROC"],
            ["Two-tier susceptibility maps &", "AUC-ROC validation (0.85-0.89 RF)"],
            "RO1  |  RF Local Calibration",
            "#f59e0b",
        ),
        (
            "Stage 3: Drainage Connectivity",
            ["MERIT Hydro (upa, dir, hnd) &", "WWF HydroBASINS (L9 / L10)"],
            ["Perennial channel distance, HAND,", "Borselli IC proxy & composite C_norm"],
            ["Hillslope-to-channel connectivity", "layers & sub-basin units"],
            "RO2  |  Transferable As-Is",
            "#14b8a6",
        ),
        (
            "Stage 4: Satellite Flood Extent",
            ["Sentinel-1 IW GRD (VH), JRC GSW,", "EOS-RS & UNOSAT reference maps"],
            ["Same-orbit dSigma0 + VH water ceiling,", "slope & permanent-water masking"],
            ["Flood extent maps + Precision,", "Recall, F1, IoU & Kappa metrics"],
            "RO1-2  |  Sensor-Sensitive",
            "#3b82f6",
        ),
        (
            "Stage 5: Potential Cascading Zones",
            ["Integrated Stages 1-4 layers +", "HydroBASINS sub-catchments"],
            ["Continuous CHPI + 5-class PCHZ", "(isolated, <=90 m interface, coupled)"],
            ["Cascading-hazard zonation maps &", "landslide capture enrichment (5.2-5.4x)"],
            "RO2  |  Core Synthesis",
            "#ef4444",
        ),
        (
            "Stage 6: Cross-Country Transferability",
            ["Malaysia (Hulu Langat, 3,709 km2) vs.", "Bangladesh (CHA, 21,914 km2)"],
            ["2x2 experiment: SHARED_DEFAULT (MCI)", "vs. LOCALLY_TUNED (RF + tuned SAR)"],
            ["Comparative transferability matrix,", "v1-v2 ablation & open GEE codebase"],
            "RO3  |  Comparative Eval.",
            "#8b5cf6",
        ),
    ]

    y0, row_h, gap = 122, 92, 18
    for idx, (title, inp_lines, proc_lines, out_lines, badge, accent) in enumerate(stages):
        y = y0 + idx * (row_h + gap)
        cy = y + row_h / 2

        # Left input box
        c.rect(L_X, y, L_W, row_h, fill="#f8fafc", stroke="#cbd5e1", sw=1.2, rx=6)
        c.rect(L_X, y, 6, row_h, fill=accent, rx=2)
        c.text(L_X + 18, y + 25, f"Stage {idx+1} Inputs", size=10.8, bold=True, color="#0f172a")
        for li, ln in enumerate(inp_lines):
            c.text(L_X + 18, y + 48 + li * 17, ln, size=10.2, color="#475569")

        # Center process box
        c.rect(C_X, y, C_W, row_h, fill="#fffbeb", stroke=accent, sw=1.8, rx=6)
        c.text(C_X + C_W / 2, y + 26, title, size=12.5, bold=True, color="#0f172a", anchor="middle")
        for li, ln in enumerate(proc_lines):
            c.text(C_X + C_W / 2, y + 50 + li * 17, ln, size=10.3, color="#334155", anchor="middle")

        # Right output box
        c.rect(R_X, y, R_W, row_h, fill="#f0fdf4", stroke="#86efac", sw=1.2, rx=6)
        for li, ln in enumerate(out_lines):
            c.text(R_X + 16, y + 24 + li * 16, ln, size=10.3, bold=True, color="#14532d")
        pill_w = max(175, min(R_W - 32, len(badge) * 6.8 + 26))
        c.rect(R_X + 16, y + 58, pill_w, 22, fill=accent, fill_opacity=0.14, stroke=accent, sw=0.7, rx=11)
        c.text(R_X + 16 + pill_w / 2, y + 73, badge, size=9.8, bold=True, color=accent, anchor="middle")

        # Arrows
        c.arrow(L_X + L_W, cy, C_X - 2, cy, sw=1.6)
        c.arrow(C_X + C_W, cy, R_X - 2, cy, sw=1.6)
        if idx < len(stages) - 1:
            c.arrow(C_X + C_W / 2, y + row_h, C_X + C_W / 2, y + row_h + gap - 2, sw=1.8)

    c.text(W / 2, H - 18,
           "Methodological note: Spatial and hydrological overlap identifies potential cascading-hazard zones and is not treated as proof of direct landslide-induced flooding without independent field evidence.",
           size=9.8, italic=True, color="#64748b", anchor="middle")

    c.save(FIG_DIR / "fig1_comparative_gee_framework.svg", FIG_DIR / "fig1_comparative_gee_framework.png")


# ===========================================================================
# REUSABLE PANEL DRAWERS (used for BOTH composite figures AND individual PNGs)
# ===========================================================================
def draw_panel_box(c: DualCanvas, x, y, w, h, title, subtitle=None):
    c.rect(x, y, w, h, fill="#fafafa", stroke="#cbd5e1", sw=1.2, rx=7)
    c.text(x + 16, y + 25, title, size=12.2, bold=True, color="#0f172a")
    if subtitle:
        c.text(x + 16, y + 41, subtitle, size=9.5, color="#64748b")


# --- Fig 2 Panels ---
def draw_fig2a(c: DualCanvas, x, y, w, h, pts, scr, title="(a) Bangladesh CHA Landslides (WGS84) & UNOSAT Footprints"):
    draw_panel_box(c, x, y, w, h, title)
    mx0, my0 = x + 64, y + 42
    mw, mh = w - 92, h - 118
    lon_min, lon_max, lat_min, lat_max = 91.45, 92.65, 20.75, 23.80

    def map_xy(lon, lat):
        return (
            mx0 + (lon - lon_min) / (lon_max - lon_min) * mw,
            my0 + mh - (lat - lat_min) / (lat_max - lat_min) * mh,
        )

    c.rect(mx0, my0, mw, mh, fill="#ffffff", stroke="#94a3b8", sw=1.0)
    for lon in [91.6, 91.8, 92.0, 92.2, 92.4, 92.6]:
        gx, _ = map_xy(lon, lat_min)
        c.line(gx, my0, gx, my0 + mh, stroke="#e2e8f0", sw=0.8)
        c.text(gx, my0 + mh + 15, f"{lon:.1f}\u00b0E", size=9.2, color="#475569", anchor="middle")
    for lat in [21.0, 21.5, 22.0, 22.5, 23.0, 23.5]:
        _, gy = map_xy(lon_min, lat)
        c.line(mx0, gy, mx0 + mw, gy, stroke="#e2e8f0", sw=0.8)
        c.text(mx0 - 8, gy + 3, f"{lat:.1f}\u00b0N", size=9.2, color="#475569", anchor="end")

    for bbox, col in [
        ((91.45, 21.217, 92.107, 22.647), "#0284c7"),
        ((91.855, 21.370, 92.218, 21.778), "#0d9488"),
    ]:
        x1, y2 = map_xy(bbox[0], bbox[1])
        x2, y1 = map_xy(bbox[2], bbox[3])
        c.rect(x1, y1, x2 - x1, y2 - y1, fill=col, fill_opacity=0.10, stroke=col, sw=1.3, dash="5,3")

    for p in pts:
        if p["is_jun2017_event"] == "True":
            continue
        sx, sy = map_xy(float(p["lon"]), float(p["lat"]))
        c.circle(sx, sy, 2.2, fill="#64748b", fill_opacity=0.60)
    for p in pts:
        if p["is_jun2017_event"] != "True":
            continue
        sx, sy = map_xy(float(p["lon"]), float(p["lat"]))
        c.circle(sx, sy, 2.6, fill="#dc2626", fill_opacity=0.85)

    for dname, (dlon, dlat) in [
        ("Khagrachari", (91.90, 23.22)),
        ("Rangamati", (92.30, 22.72)),
        ("Chattogram", (91.72, 22.28)),
        ("Bandarban", (92.36, 21.92)),
        ("Cox's Bazar", (92.12, 21.10)),
    ]:
        lx, ly = map_xy(dlon, dlat)
        c.text(lx, ly, dname, size=9.2, bold=True, color="#0f172a", anchor="middle")

    # Clean dedicated legend box inside panel bottom (2 rows if narrow, or evenly spaced)
    n_j17 = scr["bangladesh_cha_landslides"]["jun2017_event_points"]
    n_oth = scr["bangladesh_cha_landslides"]["total_points"] - n_j17
    ly_box = my0 + mh + 24
    c.rect(x + 16, ly_box, w - 32, 42, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    # Row 1
    c.circle(x + 30, ly_box + 14, 3.8, fill="#dc2626")
    c.text(x + 40, ly_box + 17, f"June 2017 Monsoon Event (n = {n_j17})", size=9.4, color="#1e293b")
    c.circle(x + w / 2 + 12, ly_box + 14, 3.4, fill="#64748b")
    c.text(x + w / 2 + 22, ly_box + 17, f"Other Years 2001-2017 (n = {n_oth})", size=9.4, color="#1e293b")
    # Row 2
    c.rect(x + 25, ly_box + 26, 13, 9, fill="#0284c7", fill_opacity=0.14, stroke="#0284c7", sw=1.1, dash="3,2")
    c.text(x + 44, ly_box + 34, "UNOSAT Chittagong (30 May 2017)", size=9.2, color="#1e293b")
    c.rect(x + w / 2 + 7, ly_box + 26, 13, 9, fill="#0d9488", fill_opacity=0.14, stroke="#0d9488", sw=1.1, dash="3,2")
    c.text(x + w / 2 + 26, ly_box + 34, "UNOSAT Cox's Bazar (1 Jun 2017)", size=9.2, color="#1e293b")


def draw_fig2b(c: DualCanvas, x, y, w, h, scr, title="(b) CHA Landslide Count by District (Jun 2017 vs. Other)"):
    draw_panel_box(c, x, y, w, h, title)
    cha = scr["bangladesh_cha_landslides"]
    districts = sorted(cha["by_district"].keys(), key=lambda d: -cha["by_district"][d])
    max_d = max(cha["by_district"].values())
    cx0, cy0 = x + 108, y + 54
    cw = w - 245  # generous 137px right margin for count labels!
    row_step = (h - 130) / len(districts)
    bar_h = min(32, row_step * 0.66)

    for i, d in enumerate(districts):
        tot = cha["by_district"][d]
        j17 = cha["jun2017_by_district"].get(d, 0)
        oth = tot - j17
        yy = cy0 + i * row_step
        w_j17 = (j17 / max_d) * cw
        w_oth = (oth / max_d) * cw
        c.text(cx0 - 10, yy + bar_h * 0.65, d, size=10.5, bold=True, color="#1e293b", anchor="end")
        if w_j17 > 0:
            c.rect(cx0, yy, w_j17, bar_h, fill="#dc2626", rx=2)
        if w_oth > 0:
            c.rect(cx0 + w_j17, yy, w_oth, bar_h, fill="#94a3b8", rx=2)
        c.text(cx0 + w_j17 + w_oth + 8, yy + bar_h * 0.65, f"{tot} (Jun17: {j17})", size=9.8, color="#334155")

    ly_box = y + h - 54
    c.rect(x + 16, ly_box, w - 32, 38, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    c.rect(x + 28, ly_box + 7, 11, 11, fill="#dc2626", rx=2)
    c.text(x + 45, ly_box + 16, "June 2017 Event (incl. 14 cleaned date typos)", size=9.3, color="#1e293b")
    c.rect(x + 28, ly_box + 22, 11, 11, fill="#94a3b8", rx=2)
    c.text(x + 45, ly_box + 31, "Other Historical Years (2001-2017)", size=9.3, color="#1e293b")


def draw_fig2c(c: DualCanvas, x, y, w, h, scr, title="(c) CHA Failure Types (Slides & Flows Dominate)"):
    draw_panel_box(c, x, y, w, h, title)
    cha = scr["bangladesh_cha_landslides"]
    ftypes = sorted(cha["by_fail_type"].items(), key=lambda kv: -kv[1])
    max_ft = max(v for _, v in ftypes)
    fx0, fy0 = x + 114, y + 52
    fw = w - 225  # generous 111px right margin for '285 (39.0%)'
    row_step = (h - 115) / len(ftypes)
    bar_h = min(26, row_step * 0.66)
    colors_ft = ["#2563eb", "#ea580c", "#16a34a", "#64748b", "#9333ea", "#0891b2"]

    for i, (ft, cnt) in enumerate(ftypes):
        yy = fy0 + i * row_step
        wbar = (cnt / max_ft) * fw
        pct = 100.0 * cnt / cha["total_points"]
        c.text(fx0 - 10, yy + bar_h * 0.68, ft, size=10.4, bold=True, color="#1e293b", anchor="end")
        c.rect(fx0, yy, wbar, bar_h, fill=colors_ft[i % len(colors_ft)], rx=3)
        c.text(fx0 + wbar + 8, yy + bar_h * 0.68, f"{cnt} ({pct:.1f}%)", size=9.8, color="#334155")

    c.text(x + w / 2, y + h - 32, "Slides (39.0%) and Flows (31.5%) account for 70.5% of mapped failures,",
           size=9.4, italic=True, color="#475569", anchor="middle")
    c.text(x + w / 2, y + h - 17, "underscoring high sediment mobility and channel-coupling potential.",
           size=9.4, italic=True, color="#475569", anchor="middle")


def draw_fig2d(c: DualCanvas, x, y, w, h, scr, title="(d) Malaysia Catchments: EOS-RS Dec 2021 Flood Polygons"):
    draw_panel_box(c, x, y, w, h, title)
    mys = scr["malaysia_screening"]["eos_rs_dec2021_by_candidate"]
    mcands = [
        ("Hulu Langat /\nLangat Basin", mys["Hulu Langat / Langat Basin (Selangor)"], "#0284c7", "SELECTED"),
        ("Batang Kali /\nUlu Selangor", mys["Batang Kali / Ulu Selangor (Selangor)"], "#64748b", "Secondary"),
        ("Cameron\nHighlands", mys["Cameron Highlands (Pahang)"], "#cbd5e1", "Excluded"),
        ("Gunung Jerai /\nYan (Kedah)", mys["Gunung Jerai / Yan (Kedah)"], "#cbd5e1", "Aug 2021 alt."),
    ]
    mx0, my0 = x + 58, y + 60
    mw, mh = w - 84, h - 172
    bw = min(68, mw / 5.5)
    gap = (mw - bw * len(mcands)) / (len(mcands) + 1)

    c.line(mx0, my0 + mh, mx0 + mw, my0 + mh, stroke="#475569", sw=1.2)
    c.line(mx0, my0, mx0, my0 + mh, stroke="#475569", sw=1.2)
    for tick in [0, 250, 500, 750, 1000]:
        ty = my0 + mh - (tick / 1000.0) * mh
        c.line(mx0, ty, mx0 + mw, ty, stroke="#e2e8f0", sw=0.8)
        c.text(mx0 - 8, ty + 3, str(tick), size=9.3, color="#475569", anchor="end")

    for i, (label, cnt, col, badge) in enumerate(mcands):
        bx_i = mx0 + gap + i * (bw + gap)
        bh_i = max((cnt / 1000.0) * mh, 3 if cnt == 0 else 7)
        by_i = my0 + mh - bh_i
        c.rect(bx_i, by_i, bw, bh_i, fill=col, rx=3)
        c.text(bx_i + bw / 2, by_i - 7, str(cnt), size=10.8, bold=True, color="#0f172a", anchor="middle")
        for li, lt in enumerate(label.split("\n")):
            c.text(bx_i + bw / 2, my0 + mh + 16 + li * 13, lt, size=9.4, bold=True, color="#1e293b", anchor="middle")
        bcol = "#0369a1" if badge == "SELECTED" else "#64748b"
        c.text(bx_i + bw / 2, my0 + mh + 46, badge, size=8.8, bold=(badge == "SELECTED"), color=bcol, anchor="middle")

    c.text(x + w / 2, y + h - 32, "Hulu Langat captures 977 EOS-RS flood polygons (vs. <=37 elsewhere)",
           size=9.4, italic=True, color="#475569", anchor="middle")
    c.text(x + w / 2, y + h - 17, "plus documented Dec 2021 slope failures and GLIDE landslide history.",
           size=9.4, italic=True, color="#475569", anchor="middle")


def build_fig2():
    with open(PROC / "study_area_screening.json", encoding="utf-8") as f:
        scr = json.load(f)
    with open(PROC / "bgd_cha_landslides_wgs84.csv", encoding="utf-8") as f:
        pts = list(csv.DictReader(f))

    # Composite 4-panel figure (spacious 1220 x 880)
    W, H = 1220, 880
    c = DualCanvas(W, H)
    c.text(W / 2, 32, "Empirical Screening of Local Reference Datasets for Study-Area Selection",
           size=17, bold=True, anchor="middle")
    c.text(W / 2, 51, "Bangladesh CHA Landslide Inventory (Rabby & Li, 2020; n = 730 cleaned) & Malaysia EOS-RS Dec 2021 Sentinel-1 Flood Proxy Map",
           size=11.3, color="#475569", anchor="middle")

    draw_fig2a(c, 26, 70, 574, 390, pts, scr)
    draw_fig2b(c, 620, 70, 574, 390, scr)
    draw_fig2c(c, 26, 476, 574, 380, scr)
    draw_fig2d(c, 620, 476, 574, 380, scr)
    c.save(FIG_DIR / "fig2_local_data_screening.svg", FIG_DIR / "fig2_local_data_screening.png")

    # Individual standalone charts (680 x 470 each)
    for fname, fn in [
        ("fig2a_bgd_cha_spatial_map.png", lambda cv: draw_fig2a(cv, 16, 16, 648, 458, pts, scr, "Bangladesh CHA Landslides (WGS84) & UNOSAT 2017 Footprints")),
        ("fig2b_bgd_cha_by_district.png", lambda cv: draw_fig2b(cv, 16, 16, 648, 458, scr, "CHA Landslide Count by District (Jun 2017 vs. Other Years)")),
        ("fig2c_bgd_cha_failure_types.png", lambda cv: draw_fig2c(cv, 16, 16, 648, 458, scr, "CHA Landslide Failure Mechanisms (n = 730)")),
        ("fig2d_mys_study_area_screening.png", lambda cv: draw_fig2d(cv, 16, 16, 648, 458, scr, "Malaysia Study-Area Screening: EOS-RS Dec 2021 Flood Polygons")),
    ]:
        ic = DualCanvas(680, 490)
        fn(ic)
        ic.save(None, IND_DIR / fname)


# --- Fig 3 Panels ---
def draw_fig3a(c: DualCanvas, x, y, w, h, mys_d, bgd_d, title="(a) Stage 1: Hydro-Meteorological Drivers (mm)"):
    draw_panel_box(c, x, y, w, h, title)
    metrics_r = [
        ("CHIRPS\nEvent Mean", float(mys_d["rain_event_mean_mm"]), float(bgd_d["rain_event_mean_mm"])),
        ("CHIRPS\nEvent P90", float(mys_d["rain_event_p90_mm"]), float(bgd_d["rain_event_p90_mm"])),
        ("CHIRPS\nPeak 24h", float(mys_d["rain_peak24h_max_mm"]), float(bgd_d["rain_peak24h_max_mm"])),
        ("14-Day\nAntecedent", float(mys_d["rain_ant14d_mean_mm"]), float(bgd_d["rain_ant14d_mean_mm"])),
        ("GPM IMERG\nEvent Mean", float(mys_d["imerg_event_mean_mm"]), float(bgd_d["imerg_event_mean_mm"])),
    ]
    x0, y0 = x + 56, y + 54
    pw, ph = w - 82, h - 148
    ymax = 500.0
    c.line(x0, y0 + ph, x0 + pw, y0 + ph, stroke="#475569", sw=1.2)
    c.line(x0, y0, x0, y0 + ph, stroke="#475569", sw=1.2)
    for tk in [0, 100, 200, 300, 400, 500]:
        ty = y0 + ph - (tk / ymax) * ph
        c.line(x0, ty, x0 + pw, ty, stroke="#e2e8f0", sw=0.8)
        c.text(x0 - 8, ty + 3, str(tk), size=9.2, color="#475569", anchor="end")

    grp_w = pw / len(metrics_r)
    bar_w = min(28, grp_w * 0.34)
    for i, (lbl, vm, vb) in enumerate(metrics_r):
        gx = x0 + i * grp_w + grp_w / 2
        hm, hb = (vm / ymax) * ph, (vb / ymax) * ph
        c.rect(gx - bar_w - 2, y0 + ph - hm, bar_w, hm, fill="#0284c7", rx=2)
        c.text(gx - bar_w / 2 - 2, y0 + ph - hm - 5, f"{vm:.0f}", size=9.0, bold=True, color="#0369a1", anchor="middle")
        c.rect(gx + 2, y0 + ph - hb, bar_w, hb, fill="#ea580c", rx=2)
        c.text(gx + bar_w / 2 + 2, y0 + ph - hb - 5, f"{vb:.0f}", size=9.0, bold=True, color="#c2410c", anchor="middle")
        for li, ln in enumerate(lbl.split("\n")):
            c.text(gx, y0 + ph + 15 + li * 12, ln, size=9.0, color="#1e293b", anchor="middle")

    ly_box = y + h - 44
    c.rect(x + 16, ly_box, w - 32, 30, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    c.rect(x + 30, ly_box + 9, 11, 11, fill="#0284c7", rx=2)
    c.text(x + 47, ly_box + 18, "Malaysia (Hulu Langat, Dec 2021)", size=9.4, color="#1e293b")
    c.rect(x + w / 2 + 10, ly_box + 9, 11, 11, fill="#ea580c", rx=2)
    c.text(x + w / 2 + 27, ly_box + 18, "Bangladesh (CHA Corridor, Jun 2017)", size=9.4, color="#1e293b")


def draw_fig3b(c: DualCanvas, x, y, w, h, mys_d, mys_t, bgd_d, bgd_t, title="(b) Stage 2: Inventory-Free (MCI) vs. Calibrated (RF) AUC-ROC"):
    draw_panel_box(c, x, y, w, h, title)
    x0, y0 = x + 56, y + 54
    pw, ph = w - 82, h - 148
    c.line(x0, y0 + ph, x0 + pw, y0 + ph, stroke="#475569", sw=1.2)
    c.line(x0, y0, x0, y0 + ph, stroke="#475569", sw=1.2)
    for tk in [0.0, 0.2, 0.4, 0.5, 0.6, 0.8, 1.0]:
        ty = y0 + ph - tk * ph
        c.line(x0, ty, x0 + pw, ty, stroke=("#dc2626" if tk == 0.5 else "#e2e8f0"),
               sw=(1.1 if tk == 0.5 else 0.8), dash=("4,3" if tk == 0.5 else None))
        c.text(x0 - 8, ty + 3, f"{tk:.1f}", size=9.2, color="#475569", anchor="end")

    auc_groups = [
        ("Malaysia (n = 57)", float(mys_d["mci_auc_roc"]), float(mys_d["rf_auc_roc"]), float(mys_t["rf_auc_roc"])),
        ("Bangladesh (n = 631)", float(bgd_d["mci_auc_roc"]), float(bgd_d["rf_auc_roc"]), float(bgd_t["rf_auc_roc"])),
    ]
    g2_w = pw / 2
    b2_w = min(44, g2_w * 0.22)
    cols_auc = ["#94a3b8", "#3b82f6", "#15803d"]
    for i, (lbl, mci, rfd, rft) in enumerate(auc_groups):
        gx = x0 + i * g2_w + g2_w / 2
        for val, off, col in zip([mci, rfd, rft], [-b2_w - 10, 0, b2_w + 10], cols_auc):
            hh = val * ph
            xx = gx + off - b2_w / 2
            c.rect(xx, y0 + ph - hh, b2_w, hh, fill=col, rx=3)
            c.text(xx + b2_w / 2, y0 + ph - hh - 6, f"{val:.3f}", size=9.8, bold=True, color="#0f172a", anchor="middle")
        c.text(gx, y0 + ph + 19, lbl, size=10.5, bold=True, color="#1e293b", anchor="middle")

    ly_box = y + h - 44
    c.rect(x + 16, ly_box, w - 32, 30, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    leg_items = [("Tier A MCI (Inv.-free)", "#94a3b8"), ("Tier B RF (Default)", "#3b82f6"), ("Tier B RF (Tuned)", "#15803d")]
    seg = (w - 48) / 3
    for idx, (ll, col) in enumerate(leg_items):
        lx = x + 28 + idx * seg
        c.rect(lx, ly_box + 9, 11, 11, fill=col, rx=2)
        c.text(lx + 16, ly_box + 18, ll, size=9.2, color="#1e293b")


def draw_fig3c(c: DualCanvas, x, y, w, h, mys_d, mys_t, bgd_d, bgd_t, title="(c) Stage 5: Non-Background PCHZ Area (% of Basin AOI)"):
    draw_panel_box(c, x, y, w, h, title)
    rows_c = [
        ("MYS Default (MCI)", mys_d),
        ("MYS Tuned (RF)", mys_t),
        ("BGD Default (MCI)", bgd_d),
        ("BGD Tuned (RF)", bgd_t),
    ]
    fx0, fy0 = x + 132, y + 54
    fw = w - 260  # generous 128px right margin so '35.7% total / C3+C4: 2.58%' fits cleanly!
    max_pct = 40.0
    row_step = (h - 148) / len(rows_c)
    bar_h = min(30, row_step * 0.58)

    for i, (lbl, r) in enumerate(rows_c):
        aoi = float(r["aoi_area_km2"])
        p1 = 100.0 * float(r["pchz_c1_isolated_ls_km2"]) / aoi
        p2 = 100.0 * float(r["pchz_c2_isolated_flood_km2"]) / aoi
        p3 = 100.0 * float(r["pchz_c3_direct_overlap_km2"]) / aoi
        p4 = 100.0 * float(r["pchz_c4_coupled_cascading_km2"]) / aoi
        yy = fy0 + i * row_step
        c.text(fx0 - 10, yy + bar_h * 0.65, lbl, size=9.8, bold=True, color="#1e293b", anchor="end")
        cur = fx0
        for val, col in [(p1, "#f59e0b"), (p2, "#3b82f6"), (p3, "#9333ea"), (p4, "#dc2626")]:
            ww = (val / max_pct) * fw
            if ww > 0.5:
                c.rect(cur, yy, ww, bar_h, fill=col)
                cur += ww
        tot_h = p1 + p2 + p3 + p4
        c.text(cur + 8, yy + bar_h * 0.44, f"{tot_h:.1f}% total", size=9.2, bold=True, color="#0f172a")
        c.text(cur + 8, yy + bar_h * 0.88, f"C3+C4: {p3+p4:.2f}%", size=8.8, color="#b91c1c")

    axis_y = fy0 + len(rows_c) * row_step - 4
    c.line(fx0, axis_y, fx0 + fw, axis_y, stroke="#475569", sw=1.0)
    for tk in [0, 10, 20, 30, 40]:
        tx = fx0 + (tk / max_pct) * fw
        c.text(tx, axis_y + 14, f"{tk}%", size=9.0, color="#475569", anchor="middle")

    ly_box = y + h - 44
    c.rect(x + 16, ly_box, w - 32, 30, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    leg_c = [("C1 Isolated LS", "#f59e0b"), ("C2 Flood", "#3b82f6"), ("C3 Interface", "#9333ea"), ("C4 Coupled", "#dc2626")]
    seg = (w - 44) / 4
    for idx, (ll, col) in enumerate(leg_c):
        lx = x + 26 + idx * seg
        c.rect(lx, ly_box + 9, 10, 10, fill=col, rx=2)
        c.text(lx + 14, ly_box + 18, ll, size=9.0, color="#1e293b")


def draw_fig3d(c: DualCanvas, x, y, w, h, mys_d, mys_t, bgd_d, bgd_t, title="(d) Landslide Capture vs. High-Hazard Area (Enrichment)"):
    draw_panel_box(c, x, y, w, h, title)
    rows_c = [
        ("MYS Default\n(MCI)", mys_d),
        ("MYS Tuned\n(RF)", mys_t),
        ("BGD Default\n(MCI)", bgd_d),
        ("BGD Tuned\n(RF)", bgd_t),
    ]
    x0, y0 = x + 54, y + 54
    pw, ph = w - 80, h - 166
    c.line(x0, y0 + ph, x0 + pw, y0 + ph, stroke="#475569", sw=1.2)
    c.line(x0, y0, x0, y0 + ph, stroke="#475569", sw=1.2)
    for tk in [0, 20, 40, 60, 80]:
        ty = y0 + ph - (tk / 80.0) * ph
        c.line(x0, ty, x0 + pw, ty, stroke="#e2e8f0", sw=0.8)
        c.text(x0 - 8, ty + 3, f"{tk}%", size=9.2, color="#475569", anchor="end")

    gd_w = pw / len(rows_c)
    bd_w = min(28, gd_w * 0.28)
    for i, (lbl, r) in enumerate(rows_c):
        aoi = float(r["aoi_area_km2"])
        hzp = 100.0 * (
            float(r["pchz_c1_isolated_ls_km2"])
            + float(r["pchz_c3_direct_overlap_km2"])
            + float(r["pchz_c4_coupled_cascading_km2"])
        ) / aoi
        capp = float(r["ls_captured_in_c1_c3_c4_pct"])
        enr = capp / max(hzp, 0.01)
        gx = x0 + i * gd_w + gd_w / 2
        hh_hz, hh_cp = (hzp / 80.0) * ph, (capp / 80.0) * ph
        c.rect(gx - bd_w - 2, y0 + ph - hh_hz, bd_w, hh_hz, fill="#cbd5e1", rx=2)
        c.text(gx - bd_w / 2 - 2, y0 + ph - hh_hz - 5, f"{hzp:.1f}%", size=8.8, color="#475569", anchor="middle")
        c.rect(gx + 2, y0 + ph - hh_cp, bd_w, hh_cp, fill="#dc2626", rx=2)
        c.text(gx + bd_w / 2 + 2, y0 + ph - hh_cp - 5, f"{capp:.1f}%", size=9.2, bold=True, color="#991b1b", anchor="middle")
        for li, ln in enumerate(lbl.split("\n")):
            c.text(gx, y0 + ph + 15 + li * 12, ln, size=8.9, bold=(li == 0), color="#1e293b", anchor="middle")
        c.text(gx, y0 + ph + 41, f"{enr:.1f}\u00d7 enrich.", size=9.2, bold=True, color="#0369a1", anchor="middle")

    ly_box = y + h - 44
    c.rect(x + 16, ly_box, w - 32, 30, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    c.rect(x + 28, ly_box + 9, 11, 11, fill="#cbd5e1", rx=2)
    c.text(x + 45, ly_box + 18, "Mapped C1+C3+C4 Area (% AOI)", size=9.2, color="#1e293b")
    c.rect(x + w / 2 + 12, ly_box + 9, 11, 11, fill="#dc2626", rx=2)
    c.text(x + w / 2 + 29, ly_box + 18, "Inventory Landslides Captured (%)", size=9.2, color="#1e293b")


def build_fig3():
    v2 = load_stage6_csv(GEE_OUT / "Stage6_Transferability_Comparison_MYS_BGD_v2.csv")
    mys_d = v2[("Malaysia", "SHARED_DEFAULT")]
    mys_t = v2[("Malaysia", "LOCALLY_TUNED")]
    bgd_d = v2[("Bangladesh", "SHARED_DEFAULT")]
    bgd_t = v2[("Bangladesh", "LOCALLY_TUNED")]

    W, H = 1240, 860
    c = DualCanvas(W, H)
    c.text(W / 2, 32, "Comparative Google Earth Engine Multi-Hazard Results: Malaysia vs. Bangladesh (v2 Calibrated)",
           size=17, bold=True, anchor="middle")
    c.text(W / 2, 51, "Derived from Stage6_Transferability_Comparison_MYS_BGD_v2.csv (Hulu Langat Dec 2021 vs. CHA Corridor Jun 2017)",
           size=11.3, color="#475569", anchor="middle")

    draw_fig3a(c, 26, 70, 584, 376, mys_d, bgd_d)
    draw_fig3b(c, 630, 70, 584, 376, mys_d, mys_t, bgd_d, bgd_t)
    draw_fig3c(c, 26, 464, 584, 376, mys_d, mys_t, bgd_d, bgd_t)
    draw_fig3d(c, 630, 464, 584, 376, mys_d, mys_t, bgd_d, bgd_t)
    c.save(FIG_DIR / "fig3_gee_comparative_results.svg", FIG_DIR / "fig3_gee_comparative_results.png")

    for fname, fn in [
        ("fig3a_rainfall_drivers.png", lambda cv: draw_fig3a(cv, 16, 16, 648, 438, mys_d, bgd_d, "Stage 1: Hydro-Meteorological Drivers — Malaysia vs. Bangladesh (mm)")),
        ("fig3b_susceptibility_auc.png", lambda cv: draw_fig3b(cv, 16, 16, 648, 438, mys_d, mys_t, bgd_d, bgd_t, "Stage 2: Inventory-Free (MCI) vs. Calibrated (RF) AUC-ROC")),
        ("fig3c_pchz_hazard_area.png", lambda cv: draw_fig3c(cv, 16, 16, 648, 438, mys_d, mys_t, bgd_d, bgd_t, "Stage 5: Non-Background PCHZ Hazard Footprint (% of Basin AOI)")),
        ("fig3d_landslide_capture_enrichment.png", lambda cv: draw_fig3d(cv, 16, 16, 648, 438, mys_d, mys_t, bgd_d, bgd_t, "Stage 5: Landslide Capture Rate & Spatial Enrichment")),
    ]:
        ic = DualCanvas(680, 470)
        fn(ic)
        ic.save(None, IND_DIR / fname)


# --- Fig 4 Panels ---
def draw_fig4a(c: DualCanvas, x, y, w, h, v1, v2, title="(a) Sentinel-1 Flood Area: v1 vs. v2 (km\u00b2)"):
    draw_panel_box(c, x, y, w, h, title, subtitle="Mixed-orbit Otsu (v1) vs. same-orbit dual-VH criterion (v2)")
    items_a = [
        ("MYS\nDefault", float(v1[("Malaysia", "SHARED_DEFAULT")]["s1_flood_area_km2"]), float(v2[("Malaysia", "SHARED_DEFAULT")]["s1_flood_area_km2"])),
        ("MYS\nTuned", float(v1[("Malaysia", "LOCALLY_TUNED")]["s1_flood_area_km2"]), float(v2[("Malaysia", "LOCALLY_TUNED")]["s1_flood_area_km2"])),
        ("BGD\nDefault", float(v1[("Bangladesh", "SHARED_DEFAULT")]["s1_flood_area_km2"]), float(v2[("Bangladesh", "SHARED_DEFAULT")]["s1_flood_area_km2"])),
        ("BGD\nTuned", float(v1[("Bangladesh", "LOCALLY_TUNED")]["s1_flood_area_km2"]), float(v2[("Bangladesh", "LOCALLY_TUNED")]["s1_flood_area_km2"])),
    ]
    x0, y0 = x + 56, y + 66
    pw, ph, ymax = w - 82, h - 160, 1000.0
    c.line(x0, y0 + ph, x0 + pw, y0 + ph, stroke="#475569", sw=1.2)
    c.line(x0, y0, x0, y0 + ph, stroke="#475569", sw=1.2)
    for tk in [0, 250, 500, 750, 1000]:
        ty = y0 + ph - (tk / ymax) * ph
        c.line(x0, ty, x0 + pw, ty, stroke="#e2e8f0", sw=0.8)
        c.text(x0 - 8, ty + 3, str(tk), size=9.2, color="#475569", anchor="end")

    gw, bw = pw / 4, min(34, pw / 12)
    for i, (lbl, a1, a2) in enumerate(items_a):
        gx = x0 + i * gw + gw / 2
        h1, h2 = (a1 / ymax) * ph, max((a2 / ymax) * ph, 3.5)
        c.rect(gx - bw - 3, y0 + ph - h1, bw, h1, fill="#fca5a5", stroke="#dc2626", sw=0.8, rx=2)
        c.text(gx - bw / 2 - 3, y0 + ph - h1 - 5, f"{a1:.0f}", size=9.0, color="#991b1b", anchor="middle")
        c.rect(gx + 3, y0 + ph - h2, bw, h2, fill="#0284c7", rx=2)
        c.text(gx + bw / 2 + 3, y0 + ph - h2 - 5, f"{a2:.1f}", size=9.0, bold=True, color="#0369a1", anchor="middle")
        for li, ln in enumerate(lbl.split("\n")):
            c.text(gx, y0 + ph + 15 + li * 12, ln, size=9.4, color="#1e293b", anchor="middle")

    ly_box = y + h - 44
    c.rect(x + 16, ly_box, w - 32, 30, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    c.rect(x + 28, ly_box + 9, 11, 11, fill="#fca5a5", stroke="#dc2626", sw=0.8, rx=2)
    c.text(x + 45, ly_box + 18, "v1 Mixed-Orbit Otsu (km\u00b2)", size=9.2, color="#1e293b")
    c.rect(x + w / 2 + 6, ly_box + 9, 11, 11, fill="#0284c7", rx=2)
    c.text(x + w / 2 + 23, ly_box + 18, "v2 Same-Orbit Dual-VH (km\u00b2)", size=9.2, color="#1e293b")


def draw_fig4b(c: DualCanvas, x, y, w, h, v1, v2, title="(b) Validation Metric Gains: v1 vs. v2"):
    draw_panel_box(c, x, y, w, h, title, subtitle="Susceptibility AUC-ROC & Bangladesh flood F1 improvement")
    items_b = [
        ("BGD MCI\nAUC-ROC", float(v1[("Bangladesh", "SHARED_DEFAULT")]["mci_auc_roc"]), float(v2[("Bangladesh", "SHARED_DEFAULT")]["mci_auc_roc"])),
        ("BGD RF\nAUC-ROC", float(v1[("Bangladesh", "SHARED_DEFAULT")]["rf_auc_roc"]), float(v2[("Bangladesh", "SHARED_DEFAULT")]["rf_auc_roc"])),
        ("MYS RF\nAUC-ROC", float(v1[("Malaysia", "LOCALLY_TUNED")]["rf_auc_roc"]), float(v2[("Malaysia", "LOCALLY_TUNED")]["rf_auc_roc"])),
        ("BGD Flood\nF1 Score", float(v1[("Bangladesh", "LOCALLY_TUNED")]["flood_val_f1"]), float(v2[("Bangladesh", "LOCALLY_TUNED")]["flood_val_f1"])),
    ]
    x0, y0 = x + 56, y + 66
    pw, ph = w - 82, h - 160
    c.line(x0, y0 + ph, x0 + pw, y0 + ph, stroke="#475569", sw=1.2)
    c.line(x0, y0, x0, y0 + ph, stroke="#475569", sw=1.2)
    for tk in [0.0, 0.25, 0.50, 0.75, 1.0]:
        ty = y0 + ph - tk * ph
        c.line(x0, ty, x0 + pw, ty, stroke="#e2e8f0", sw=0.8)
        c.text(x0 - 8, ty + 3, f"{tk:.2f}", size=9.2, color="#475569", anchor="end")

    gw, bw = pw / 4, min(34, pw / 12)
    for i, (lbl, m1, m2) in enumerate(items_b):
        gx = x0 + i * gw + gw / 2
        h1, h2 = m1 * ph, m2 * ph
        c.rect(gx - bw - 3, y0 + ph - h1, bw, h1, fill="#cbd5e1", rx=2)
        c.text(gx - bw / 2 - 3, y0 + ph - h1 - 5, f"{m1:.3f}", size=9.0, color="#475569", anchor="middle")
        c.rect(gx + 3, y0 + ph - h2, bw, h2, fill="#16a34a", rx=2)
        c.text(gx + bw / 2 + 3, y0 + ph - h2 - 5, f"{m2:.3f}", size=9.2, bold=True, color="#15803d", anchor="middle")
        for li, ln in enumerate(lbl.split("\n")):
            c.text(gx, y0 + ph + 15 + li * 12, ln, size=9.4, color="#1e293b", anchor="middle")

    ly_box = y + h - 44
    c.rect(x + 16, ly_box, w - 32, 30, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    c.rect(x + 28, ly_box + 9, 11, 11, fill="#cbd5e1", rx=2)
    c.text(x + 45, ly_box + 18, "v1 Baseline", size=9.2, color="#1e293b")
    c.rect(x + w / 2 + 6, ly_box + 9, 11, 11, fill="#16a34a", rx=2)
    c.text(x + w / 2 + 23, ly_box + 18, "v2 Physically Refined", size=9.2, color="#1e293b")


def build_fig4():
    v1 = load_stage6_csv(GEE_OUT / "Stage6_Transferability_Comparison_MYS_BGD.csv")
    v2 = load_stage6_csv(GEE_OUT / "Stage6_Transferability_Comparison_MYS_BGD_v2.csv")

    W, H = 1200, 470
    c = DualCanvas(W, H)
    c.text(W / 2, 30, "Methodological Calibration Ablation: Baseline v1 vs. Physically Refined v2 GEE Pipeline",
           size=16, bold=True, anchor="middle")
    c.text(W / 2, 49, "Impact of same-orbit Sentinel-1 pairing + specular VH ceiling (Stage 4) and slope-gated SPI MCI / RF integration (Stages 2 & 5)",
           size=11, color="#475569", anchor="middle")

    draw_fig4a(c, 26, 68, 564, 382, v1, v2)
    draw_fig4b(c, 610, 68, 564, 382, v1, v2)
    c.save(FIG_DIR / "fig4_calibration_ablation_v1_v2.svg", FIG_DIR / "fig4_calibration_ablation_v1_v2.png")

    for fname, fn in [
        ("fig4a_ablation_flood_area.png", lambda cv: draw_fig4a(cv, 16, 16, 648, 438, v1, v2, "Ablation: Sentinel-1 Detected Flood Area — v1 vs. v2 (km\u00b2)")),
        ("fig4b_ablation_validation_metrics.png", lambda cv: draw_fig4b(cv, 16, 16, 648, 438, v1, v2, "Ablation: Validation Metric Gains — v1 vs. v2")),
    ]:
        ic = DualCanvas(680, 470)
        fn(ic)
        ic.save(None, IND_DIR / fname)


# --- Fig 5: Daily CHIRPS Rainfall Hydrographs (from Stage 1 GEE CSV exports) ---
def load_daily_rain(path: Path) -> list[tuple[str, float]]:
    rows = []
    with open(path, encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            rows.append((r["date"].strip(), float(r["chirps_mean_mm"])))
    rows.sort(key=lambda x: x[0])
    return rows


def draw_daily_hydrograph(c: DualCanvas, x, y, w, h, data, event_start, event_end,
                          title, subtitle, bar_color, event_color, annotations=None):
    draw_panel_box(c, x, y, w, h, title, subtitle=subtitle)
    x0, y0 = x + 56, y + 66
    pw, ph = w - 110, h - 148  # right margin for secondary cumulative axis!
    n = len(data)
    ymax_daily = 110.0

    # Cumulative rainfall
    cum = []
    tot = 0.0
    for _, v in data:
        tot += v
        cum.append(tot)
    ymax_cum = max(600.0, math.ceil(tot / 100.0) * 100.0)

    # Shaded event window
    ev_i0 = next((i for i, (d, _) in enumerate(data) if d >= event_start), 0)
    ev_i1 = max((i for i, (d, _) in enumerate(data) if d <= event_end), default=n - 1)
    step = pw / n
    ex0 = x0 + ev_i0 * step
    ex1 = x0 + (ev_i1 + 1) * step
    c.rect(ex0, y0, ex1 - ex0, ph, fill="#fef2f2", stroke="#fca5a5", sw=0.8)

    # Axes & horizontal grid
    c.line(x0, y0 + ph, x0 + pw, y0 + ph, stroke="#334155", sw=1.2)
    c.line(x0, y0, x0, y0 + ph, stroke="#334155", sw=1.2)
    c.line(x0 + pw, y0, x0 + pw, y0 + ph, stroke="#475569", sw=1.0)

    for tk in [0, 20, 40, 60, 80, 100]:
        ty = y0 + ph - (tk / ymax_daily) * ph
        c.line(x0, ty, x0 + pw, ty, stroke="#e2e8f0", sw=0.7)
        c.text(x0 - 7, ty + 3, str(tk), size=9.0, color="#334155", anchor="end")

    for k in range(0, 5):
        cv = ymax_cum * k / 4.0
        ty = y0 + ph - (cv / ymax_cum) * ph
        c.text(x0 + pw + 7, ty + 3, f"{cv:.0f}", size=8.8, color="#475569", anchor="start")

    c.text(x0, y0 - 8, "Daily (mm/d)", size=8.6, bold=True, color="#334155", anchor="start")
    c.text(x0 + pw, y0 - 8, "Cum. (mm)", size=8.6, bold=True, color="#475569", anchor="end")

    # Daily bars
    bw = max(4.0, step * 0.72)
    for i, (d, v) in enumerate(data):
        is_ev = (event_start <= d <= event_end)
        bx = x0 + i * step + (step - bw) / 2
        bh = (min(v, ymax_daily) / ymax_daily) * ph
        if bh > 0.4:
            c.rect(bx, y0 + ph - bh, bw, bh, fill=(event_color if is_ev else bar_color), rx=1)

    # Cumulative line
    pts_cum = [(x0 + (i + 0.5) * step, y0 + ph - (cv / ymax_cum) * ph) for i, cv in enumerate(cum)]
    for i in range(len(pts_cum) - 1):
        c.line(pts_cum[i][0], pts_cum[i][1], pts_cum[i + 1][0], pts_cum[i + 1][1], stroke="#0f172a", sw=1.8)

    # X-axis date ticks (every 6 days + last day)
    tick_idx = list(range(0, n, 6))
    if (n - 1) not in tick_idx and (n - 1 - tick_idx[-1]) >= 4:
        tick_idx.append(n - 1)
    for i in tick_idx:
        tx = x0 + (i + 0.5) * step
        c.line(tx, y0 + ph, tx, y0 + ph + 4, stroke="#475569", sw=1.0)
        lbl = data[i][0][5:]  # MM-DD
        c.text(tx, y0 + ph + 16, lbl, size=8.6, color="#334155", anchor="middle")

    # Annotations for major storm peaks: (date_str, label, y_off, x_off)
    if annotations:
        for ann in annotations:
            date_str, label, y_off = ann[0], ann[1], ann[2]
            x_off = ann[3] if len(ann) > 3 else 0
            idx = next((i for i, (d, _) in enumerate(data) if d == date_str), None)
            if idx is not None:
                ax_p = x0 + (idx + 0.5) * step + x_off
                ay_p = y0 + ph - (data[idx][1] / ymax_daily) * ph
                c.text(ax_p, max(y0 + 13, ay_p - y_off), label, size=8.4, bold=True, color="#991b1b", anchor="middle")

    # Clean bottom legend box
    ly_box = y + h - 42
    c.rect(x + 16, ly_box, w - 32, 28, fill="#ffffff", stroke="#e2e8f0", sw=0.9, rx=4)
    c.rect(x + 26, ly_box + 8, 10, 10, fill=bar_color, rx=2)
    c.text(x + 41, ly_box + 17, "Pre-event daily rain", size=8.8, color="#1e293b")
    c.rect(x + w * 0.34, ly_box + 8, 10, 10, fill=event_color, rx=2)
    c.text(x + w * 0.34 + 15, ly_box + 17, "Target event window", size=8.8, color="#1e293b")
    c.line(x + w * 0.68, ly_box + 13, x + w * 0.68 + 16, ly_box + 13, stroke="#0f172a", sw=2.0)
    c.text(x + w * 0.68 + 21, ly_box + 17, f"Cumulative ({tot:.0f} mm)", size=8.8, color="#1e293b")


def build_fig5():
    mys_p = GEE_OUT / "Stage1_Daily_Rainfall_MYS_HULU_LANGAT_2021.csv"
    bgd_p = GEE_OUT / "Stage1_Daily_Rainfall_BGD_CHA_2017.csv"
    if not (mys_p.exists() and bgd_p.exists()):
        return
    mys_d = load_daily_rain(mys_p)
    bgd_d = load_daily_rain(bgd_p)

    W, H = 1220, 480
    c = DualCanvas(W, H)
    c.text(W / 2, 30, "Daily Catchment-Mean CHIRPS Rainfall Hydrographs (30-Day Pre-Conditioning & Event Window)",
           size=16, bold=True, anchor="middle")
    c.text(W / 2, 49, "Contrast between short convective burst in Malaysia (TD 29W, Dec 2021) and double-peak monsoon pre-conditioning in Bangladesh (May-Jun 2017)",
           size=10.8, color="#475569", anchor="middle")

    draw_daily_hydrograph(
        c, 26, 68, 574, 392, mys_d, "2021-12-16", "2021-12-23",
        "(a) Malaysia: Hulu Langat / Langat Basin (Nov-Dec 2021)",
        "Peak 3-day TD 29W burst: 172.3 mm (16-18 Dec; 69.8 mm on 17 Dec)",
        "#60a5fa", "#dc2626",
        annotations=[("2021-12-17", "69.8 mm", 6, 12)],
    )
    draw_daily_hydrograph(
        c, 620, 68, 574, 392, bgd_d, "2017-06-11", "2017-06-18",
        "(b) Bangladesh: CHA Corridor (May-Jun 2017)",
        "Double-peak regime: Cyclone Mora (290.5 mm) -> 12-13 Jun storm (173.6 mm)",
        "#fdba74", "#dc2626",
        annotations=[("2017-06-01", "Mora: 97-99 mm/d", 8, -8), ("2017-06-12", "95.1 mm", 6, 0)],
    )
    c.save(FIG_DIR / "fig5_daily_rainfall_hydrographs.svg", FIG_DIR / "fig5_daily_rainfall_hydrographs.png")

    # Individual standalone hydrograph PNGs
    ic1 = DualCanvas(680, 470)
    draw_daily_hydrograph(
        ic1, 16, 16, 648, 438, mys_d, "2021-12-16", "2021-12-23",
        "Malaysia (Hulu Langat): Daily CHIRPS Rainfall Hydrograph",
        "16 Nov - 23 Dec 2021 | TD 29W 3-day core (16-18 Dec) = 172.3 mm",
        "#60a5fa", "#dc2626",
        annotations=[("2021-12-17", "69.8 mm (17 Dec)", 6, 16)],
    )
    ic1.save(None, IND_DIR / "fig5a_mys_daily_rainfall.png")

    ic2 = DualCanvas(680, 470)
    draw_daily_hydrograph(
        ic2, 16, 16, 648, 438, bgd_d, "2017-06-11", "2017-06-18",
        "Bangladesh (CHA Corridor): Daily CHIRPS Rainfall Hydrograph",
        "12 May - 18 Jun 2017 | Cyclone Mora (290.5 mm) -> Jun 12-13 storm (173.6 mm)",
        "#fdba74", "#dc2626",
        annotations=[("2017-06-01", "Mora (97-99 mm/d)", 8, -8), ("2017-06-12", "95.1 mm", 6, 0)],
    )
    ic2.save(None, IND_DIR / "fig5b_bgd_daily_rainfall.png")


if __name__ == "__main__":
    build_fig1()
    build_fig2()
    build_fig3()
    build_fig4()
    build_fig5()
    print("Generated all composite (SVG+PNG) and individual (PNG) figures cleanly!")
