#!/usr/bin/env python3
"""
Build a classic, all-black academic journal manuscript (.docx) from
docs/manuscript_draft.md and the high-resolution PNG figures in figures/.

Design rules:
  - 100% black (#000000) Times New Roman typography throughout (zero color accents)
  - Classic three-line ("booktabs") black-and-white academic tables (no fills, no zebra stripes)
  - Native Office Math Markup Language (OMML <m:oMath>) for numbered equations (1)-(6)
    with real stacked fractions, square roots, subscripts, and superscripts
  - True WordprocessingML <w:vertAlign> subscripts/superscripts for all inline math variables

Output: docs/Comparative_GEE_Cascading_Hazards_Manuscript.docx
"""

import html
import re
import struct
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MD_PATH = ROOT / "docs" / "manuscript_draft.md"
FIG_DIR = ROOT / "figures"
DOCX_OUT = ROOT / "docs" / "Comparative_GEE_Cascading_Hazards_Manuscript.docx"

W_NS = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
M_NS = "http://schemas.openxmlformats.org/officeDocument/2006/math"
R_NS = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
WP_NS = "http://schemas.openxmlformats.org/drawingml/2006/wordprocessingDrawing"
A_NS = "http://schemas.openxmlformats.org/drawingml/2006/main"
PIC_NS = "http://schemas.openxmlformats.org/drawingml/2006/picture"

FONT = "Times New Roman"
BLACK = "000000"


def xesc(s: str) -> str:
    return html.escape(s, quote=True)


def png_dimensions(path: Path) -> tuple[int, int]:
    b = path.read_bytes()
    assert b[:8] == b"\x89PNG\r\n\x1a\n", f"Invalid PNG: {path}"
    return struct.unpack(">II", b[16:24])


# ===========================================================================
# Native Word OMML (<m:oMath>) Equation Builders
# ===========================================================================
def m_r(txt: str, plain: bool = False) -> str:
    sty = '<m:rPr><m:sty m:val="p"/></m:rPr>' if plain else ""
    rpr = '<w:rPr><w:rFonts w:ascii="Cambria Math" w:hAnsi="Cambria Math"/><w:color w:val="000000"/><w:sz w:val="22"/></w:rPr>'
    return f'<m:r>{sty}{rpr}<m:t xml:space="preserve">{xesc(txt)}</m:t></m:r>'


def m_sub(base: str, sub: str, base_plain: bool = False, sub_plain: bool = True) -> str:
    return f"<m:sSub><m:e>{m_r(base, base_plain)}</m:e><m:sub>{m_r(sub, sub_plain)}</m:sub></m:sSub>"


def m_sup(base: str, sup: str, base_plain: bool = False, sup_plain: bool = True) -> str:
    return f"<m:sSup><m:e>{m_r(base, base_plain)}</m:e><m:sup>{m_r(sup, sup_plain)}</m:sup></m:sSup>"


def m_subsup(base: str, sub: str, sup: str) -> str:
    return (
        f"<m:sSubSup><m:e>{m_r(base, False)}</m:e>"
        f"<m:sub>{m_r(sub, True)}</m:sub>"
        f"<m:sup>{m_r(sup, True)}</m:sup></m:sSubSup>"
    )


def m_frac(num_xml: str, den_xml: str) -> str:
    return f"<m:f><m:num>{num_xml}</m:num><m:den>{den_xml}</m:den></m:f>"


def m_rad(inner_xml: str) -> str:
    return f'<m:rad><m:radPr><m:degHide m:val="1"/></m:radPr><m:deg/><m:e>{inner_xml}</m:e></m:rad>'


def m_delim(inner_xml: str, beg: str = "(", end: str = ")") -> str:
    return f'<m:d><m:dPr><m:begChr m:val="{xesc(beg)}"/><m:endChr m:val="{xesc(end)}"/></m:dPr><m:e>{inner_xml}</m:e></m:d>'


def make_numbered_equation_xml(omath_inner: str, eq_num: int) -> str:
    """Centered native Word OMML equation with right-aligned journal equation number (n)."""
    tbl_w = 9360
    eq_w = 8460
    num_w = 900
    omath = f"<m:oMathPara><m:oMath>{omath_inner}</m:oMath></m:oMathPara>"
    num_p = (
        '<w:p><w:pPr><w:spacing w:before="60" w:after="60"/><w:jc w:val="right"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/><w:color w:val="{BLACK}"/></w:rPr>'
        f'<w:t>({eq_num})</w:t></w:r></w:p>'
    )
    return (
        '<w:tbl>'
        '<w:tblPr>'
        f'<w:tblW w:w="{tbl_w}" w:type="dxa"/>'
        '<w:tblLayout w:type="fixed"/>'
        '<w:tblBorders>'
        '<w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
        '</w:tblPr>'
        f'<w:tblGrid><w:gridCol w:w="{eq_w}"/><w:gridCol w:w="{num_w}"/></w:tblGrid>'
        '<w:tr><w:trPr><w:cantSplit/></w:trPr>'
        f'<w:tc><w:tcPr><w:tcW w:w="{eq_w}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
        f'<w:p><w:pPr><w:spacing w:before="80" w:after="80"/><w:jc w:val="center"/></w:pPr>{omath}</w:p></w:tc>'
        f'<w:tc><w:tcPr><w:tcW w:w="{num_w}" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>{num_p}</w:tc>'
        '</w:tr></w:tbl>'
    )


def build_equations() -> dict[str, str]:
    # Eq (1): R_norm = 0.45 N(P_ev) + 0.35 N(P_24) + 0.20 N(P_ant,14)
    eq1 = (
        m_sub("R", "norm")
        + m_r(" = 0.45 ", True) + m_r("N") + m_delim(m_sub("P", "ev"))
        + m_r(" + 0.35 ", True) + m_r("N") + m_delim(m_sub("P", "24"))
        + m_r(" + 0.20 ", True) + m_r("N") + m_delim(m_sub("P", "ant,14"))
    )

    # Eq (2): compact two-line OMML so it never clips horizontally
    eq2_line1 = (
        m_sub("S", "MCI")
        + m_r(" = ", True) + m_sub("N", "2,98")
        + m_delim(m_sub("I", "nw") + m_r(" · ", True) + m_r("g") + m_delim(m_r("β")) + m_r(" · ", True) + m_sub("M", "0"))
        + m_r(",   where", True)
    )
    eq2_line2 = (
        m_sub("M", "0")
        + m_r(" = 0.40 ", True) + m_sub("β", "n")
        + m_r(" + 0.15 ", True) + m_sub("SPI", "n", base_plain=True)
        + m_r(" + 0.15 ", True) + m_sub("κ", "n")
        + m_r(" + 0.15", True) + m_delim(m_r("1 − ", True) + m_r("NDVI", True))
        + m_r(" + 0.15 ", True) + m_sub("W", "LC")
    )
    eq2_xml = (
        '<w:tbl>'
        '<w:tblPr>'
        '<w:tblW w:w="9360" w:type="dxa"/><w:tblLayout w:type="fixed"/>'
        '<w:tblBorders><w:top w:val="none"/><w:bottom w:val="none"/><w:left w:val="none"/>'
        '<w:right w:val="none"/><w:insideH w:val="none"/><w:insideV w:val="none"/></w:tblBorders>'
        '</w:tblPr>'
        '<w:tblGrid><w:gridCol w:w="8460"/><w:gridCol w:w="900"/></w:tblGrid>'
        '<w:tr><w:trPr><w:cantSplit/></w:trPr>'
        '<w:tc><w:tcPr><w:tcW w:w="8460" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
        f'<w:p><w:pPr><w:spacing w:before="80" w:after="20"/><w:jc w:val="center"/></w:pPr><m:oMathPara><m:oMath>{eq2_line1}</m:oMath></m:oMathPara></w:p>'
        f'<w:p><w:pPr><w:spacing w:before="20" w:after="80"/><w:jc w:val="center"/></w:pPr><m:oMathPara><m:oMath>{eq2_line2}</m:oMath></m:oMathPara></w:p>'
        '</w:tc>'
        '<w:tc><w:tcPr><w:tcW w:w="900" w:type="dxa"/><w:vAlign w:val="center"/></w:tcPr>'
        f'<w:p><w:pPr><w:spacing w:before="60" w:after="60"/><w:jc w:val="right"/></w:pPr>'
        f'<w:r><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="22"/><w:color w:val="{BLACK}"/></w:rPr><w:t>(2)</w:t></w:r></w:p></w:tc>'
        '</w:tr></w:tbl>'
    )

    # Eq (3): IC = log_10(D_up / D_dn),  D_up = W · S · sqrt(A_up),  D_dn = max(D_ch, 30) / (W · S)
    eq3 = (
        m_r("IC", True) + m_r(" = ", True) + m_sub("log", "10", base_plain=True)
        + m_delim(m_frac(m_sub("D", "up"), m_sub("D", "dn")))
        + m_r(",    ", True)
        + m_sub("D", "up") + m_r(" = ", True) + m_r("W") + m_r(" · ", True) + m_r("S") + m_r(" · ", True)
        + m_rad(m_sub("A", "up"))
        + m_r(",    ", True)
        + m_sub("D", "dn") + m_r(" = ", True)
        + m_frac(
            m_r("max", True) + m_delim(m_sub("D", "ch") + m_r(", 30", True)),
            m_r("W") + m_r(" · ", True) + m_r("S"),
        )
    )

    # Eq (4): C_norm = 0.45 N(IC) + 0.35 exp(-D_ch / 500) + 0.20 exp(-HAND / 30)
    eq4 = (
        m_sub("C", "norm")
        + m_r(" = 0.45 ", True) + m_r("N") + m_delim(m_r("IC", True))
        + m_r(" + 0.35 ", True) + m_r("exp", True)
        + m_delim(m_r("−", True) + m_frac(m_sub("D", "ch"), m_r("500", True)))
        + m_r(" + 0.20 ", True) + m_r("exp", True)
        + m_delim(m_r("−", True) + m_frac(m_r("HAND", True), m_r("30", True)))
    )

    # Eq (5): Δσ^0 = σ^0_ev − σ^0_pre
    eq5 = (
        m_r("Δ", True) + m_sup("σ", "0")
        + m_r(" = ", True) + m_subsup("σ", "ev", "0")
        + m_r(" − ", True) + m_subsup("σ", "pre", "0")
    )

    # Eq (6): CHPI = 0.20 R_norm + 0.30 S_active + 0.25 C_norm + 0.25 F_prox
    eq6 = (
        m_r("CHPI", True)
        + m_r(" = 0.20 ", True) + m_sub("R", "norm")
        + m_r(" + 0.30 ", True) + m_sub("S", "active")
        + m_r(" + 0.25 ", True) + m_sub("C", "norm")
        + m_r(" + 0.25 ", True) + m_sub("F", "prox")
    )

    return {
        "[[EQUATION_1]]": make_numbered_equation_xml(eq1, 1),
        "[[EQUATION_2]]": eq2_xml,
        "[[EQUATION_3]]": make_numbered_equation_xml(eq3, 3),
        "[[EQUATION_4]]": make_numbered_equation_xml(eq4, 4),
        "[[EQUATION_5]]": make_numbered_equation_xml(eq5, 5),
        "[[EQUATION_6]]": make_numbered_equation_xml(eq6, 6),
    }


# ===========================================================================
# True WordprocessingML Inline Math + Formatting Runs (All Black, Times New Roman)
# ===========================================================================
def w_run(txt: str, sz: int = 22, bold: bool = False, italic: bool = False, vert: str | None = None, font: str = FONT) -> str:
    rpr = [
        f'<w:rFonts w:ascii="{font}" w:hAnsi="{font}" w:cs="{font}"/>',
        f'<w:sz w:val="{sz}"/>',
        f'<w:szCs w:val="{sz}"/>',
        f'<w:color w:val="{BLACK}"/>',
    ]
    if bold:
        rpr.append("<w:b/>")
    if italic:
        rpr.append("<w:i/>")
    if vert:
        rpr.append(f'<w:vertAlign w:val="{vert}"/>')
    return f'<w:r><w:rPr>{"".join(rpr)}</w:rPr><w:t xml:space="preserve">{xesc(txt)}</w:t></w:r>'


def render_inline_math(expr: str, sz: int = 22, bold: bool = False) -> str:
    """Convert inline $...$ expression into proper Times New Roman runs with real sub/superscripts."""
    s = expr.strip()
    # Normalize LaTeX macros first
    for _ in range(2):
        s = re.sub(r"\\text\{([^{}]+)\}", r"\1", s)
    macro_map = [
        (r"\Delta", "Δ"), (r"\sigma", "σ"), (r"\beta", "β"), (r"\kappa", "κ"),
        (r"\tau", "τ"), (r"\lambda", "λ"), (r"\leq", "≤"), (r"\geq", "≥"),
        (r"\le", "≤"), (r"\ge", "≥"), (r"\in", "∈"), (r"\times", "×"),
        (r"\cdot", "·"), (r"\approx", "≈"), (r"\rightarrow", "→"),
        (r"\exp", "exp"), (r"\min", "min"), (r"\max", "max"), (r"\tan", "tan"),
        (r"\ln", "ln"), (r"\,", " "), (r"\%", "%"), (r"^\circ", "°"),
    ]
    for k, v in macro_map:
        s = s.replace(k, v)
    # Replace - between spaces or leading minus with true minus sign
    s = re.sub(r"(^|[\s(=])-(\d|\w)", r"\1−\2", s)

    # Tokenize superscripts (^{...} or ^x) and subscripts (_{...} or _x)
    out = []
    pos = 0
    pattern = re.compile(r"(_\{[^}]+\}|_[A-Za-z0-9,]+|\^\{[^}]+\}|\^[A-Za-z0-9]+)")
    for m in pattern.finditer(s):
        if m.start() > pos:
            chunk = s[pos : m.start()]
            out.append(_math_base_runs(chunk, sz, bold))
        tok = m.group(0)
        kind = "subscript" if tok.startswith("_") else "superscript"
        val = tok[2:-1] if tok[1] == "{" else tok[1:]
        out.append(w_run(val, sz=sz, bold=bold, italic=False, vert=kind))
        pos = m.end()
    if pos < len(s):
        out.append(_math_base_runs(s[pos:], sz, bold))
    return "".join(out)


def _math_base_runs(chunk: str, sz: int, bold: bool) -> str:
    """Italicize single-letter variables inside inline math, keep numbers/operators/words upright."""
    parts = re.split(r"(\b(?:exp|min|max|tan|ln|clamp|NDVI|HAND|SPI|TWI|km|dB|m)\b|[A-Za-z])", chunk)
    out = []
    for p in parts:
        if not p:
            continue
        is_var = len(p) == 1 and p.isalpha()
        out.append(w_run(p, sz=sz, bold=bold, italic=is_var))
    return "".join(out)


def inline_runs(text: str, sz: int = 22, force_bold: bool = False, force_italic: bool = False) -> str:
    """Parse $math$, **bold**, *italic*, `code`, and km² / Δσ⁰ cleanly into black Times New Roman runs."""
    # First split by $...$ inline math
    segments = re.split(r"(\$[^$]+\$)", text)
    runs = []
    for seg in segments:
        if not seg:
            continue
        if seg.startswith("$") and seg.endswith("$"):
            runs.append(render_inline_math(seg[1:-1], sz=sz, bold=force_bold))
            continue
        # Parse **bold**, *italic*, `code`
        tokens = re.split(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)", seg)
        for tok in tokens:
            if not tok:
                continue
            b, it, fnt, content = force_bold, force_italic, FONT, tok
            if tok.startswith("**") and tok.endswith("**"):
                b = True
                content = tok[2:-2].replace("`", "")
            elif tok.startswith("*") and tok.endswith("*"):
                it = True
                content = tok[1:-1].replace("`", "")
            elif tok.startswith("`") and tok.endswith("`"):
                fnt = "Courier New"
                content = tok[1:-1]
            # Render ² and ⁰ as real Word superscripts for uniform Times New Roman clarity
            sub_parts = re.split(r"([²⁰])", content)
            for sp in sub_parts:
                if not sp:
                    continue
                if sp == "²":
                    runs.append(w_run("2", sz=sz, bold=b, italic=False, vert="superscript", font=fnt))
                elif sp == "⁰":
                    runs.append(w_run("0", sz=sz, bold=b, italic=False, vert="superscript", font=fnt))
                else:
                    runs.append(w_run(sp, sz=sz, bold=b, italic=it, font=fnt))
    return "".join(runs)


def p_xml(runs_xml: str, before=0, after=120, line=276, align=None, left_ind=0, hanging=0, keep_next=False) -> str:
    ppr = [f'<w:spacing w:before="{before}" w:after="{after}" w:line="{line}" w:lineRule="auto"/>']
    if align:
        ppr.append(f'<w:jc w:val="{align}"/>')
    if left_ind or hanging:
        attrs = []
        if left_ind:
            attrs.append(f'w:left="{left_ind}"')
        if hanging:
            attrs.append(f'w:hanging="{hanging}"')
        ppr.append(f'<w:ind {" ".join(attrs)}/>')
    if keep_next:
        ppr.append("<w:keepNext/>")
    return f'<w:p><w:pPr>{"".join(ppr)}</w:pPr>{runs_xml}</w:p>'


# ===========================================================================
# Classic Three-Line ("Booktabs") Academic Table Builder (All Black & White)
# ===========================================================================
def make_booktabs_table_xml(headers: list[str], rows: list[list[str]]) -> str:
    ncols = len(headers)
    cell_sz = 15 if ncols >= 10 else (17 if ncols >= 7 else 19)
    tbl_width = 9360  # 6.5 in (1-inch standard journal margins)

    # Exact tailored column widths for wide Tables 5 (13 cols), 6 (9 cols), and 7 (11 cols) to prevent digit/word splits
    if ncols == 13:
        col_widths = [1100, 620, 680, 960, 560, 560, 680, 380, 560, 560, 580, 620, 1500]
    elif ncols == 11:
        col_widths = [1240, 980, 760, 720, 640, 640, 640, 720, 820, 820, 1380]
    elif ncols == 9:
        col_widths = [1120, 760, 1180, 1060, 940, 960, 1020, 1220, 1100]
    else:
        weights = []
        for ci in range(ncols):
            col_texts = [re.sub(r"[$\\{}]", "", headers[ci])] + [
                re.sub(r"[$\\{}]", "", r[ci]) if ci < len(r) else "" for r in rows
            ]
            max_len = max(len(t) for t in col_texts)
            max_word = max((len(w) for t in col_texts for w in re.split(r"[\s/]+", t)), default=4)
            weights.append(max(max_word * 1.12, min(max_len, 42) * 0.55, 5.5))
        w_sum = sum(weights)
        col_widths = [max(440, int(tbl_width * (w / w_sum))) for w in weights]
        col_widths[0] += tbl_width - sum(col_widths)

    grid = "".join(f'<w:gridCol w:w="{cw}"/>' for cw in col_widths)
    tbl_pr = (
        '<w:tblPr>'
        f'<w:tblW w:w="{tbl_width}" w:type="dxa"/>'
        '<w:tblLayout w:type="fixed"/>'
        '<w:tblBorders>'
        f'<w:top w:val="single" w:sz="12" w:space="0" w:color="{BLACK}"/>'
        f'<w:bottom w:val="single" w:sz="12" w:space="0" w:color="{BLACK}"/>'
        '<w:left w:val="none"/><w:right w:val="none"/>'
        '<w:insideH w:val="none"/><w:insideV w:val="none"/>'
        '</w:tblBorders>'
        '<w:tblCellMar>'
        '<w:top w:w="55" w:type="dxa"/><w:bottom w:w="55" w:type="dxa"/>'
        '<w:left w:w="55" w:type="dxa"/><w:right w:w="55" w:type="dxa"/>'
        '</w:tblCellMar>'
        '</w:tblPr>'
    )

    keep_together = len(rows) <= 10

    def build_row(cells, is_header=False, keep_row_next=False):
        tr_pr = "<w:trPr><w:tblHeader/><w:cantSplit/></w:trPr>" if is_header else "<w:trPr><w:cantSplit/></w:trPr>"
        # Classic booktabs: thin black midrule under header row ONLY; zero shading anywhere
        tc_bdr = (
            f'<w:tcBorders><w:bottom w:val="single" w:sz="6" w:space="0" w:color="{BLACK}"/></w:tcBorders>'
            if is_header
            else ""
        )
        tcs = []
        for idx, val in enumerate(cells):
            align = "center" if (is_header and ncols >= 6) or (not is_header and idx > 0 and ncols >= 6) else "left"
            runs = inline_runs(val, sz=cell_sz, force_bold=is_header)
            tc = (
                f'<w:tc><w:tcPr><w:tcW w:w="{col_widths[idx]}" w:type="dxa"/>{tc_bdr}'
                f'<w:vAlign w:val="top"/></w:tcPr>'
                f'{p_xml(runs, before=20, after=20, line=220, align=align, keep_next=keep_row_next)}</w:tc>'
            )
            tcs.append(tc)
        return f'<w:tr>{tr_pr}{"".join(tcs)}</w:tr>'

    tr_list = [build_row(headers, is_header=True, keep_row_next=keep_together)]
    for ri, r in enumerate(rows):
        padded = r + [""] * max(0, ncols - len(r))
        tr_list.append(build_row(padded[:ncols], is_header=False, keep_row_next=(keep_together and ri < len(rows) - 1)))

    return f'<w:tbl>{tbl_pr}<w:tblGrid>{grid}</w:tblGrid>{"".join(tr_list)}</w:tbl>' + p_xml("", before=0, after=40)


# ===========================================================================
# Embedded High-Resolution Figure Builder
# ===========================================================================
def make_figure_xml(rid: str, img_id: int, png_path: Path, caption: str, max_width_in: float = 6.00) -> str:
    pw, ph = png_dimensions(png_path)
    cx = int(max_width_in * 914400)
    cy = int(cx * (ph / pw))
    max_cy = int(7.4 * 914400)
    if cy > max_cy:
        cy = max_cy
        cx = int(cy * (pw / ph))

    drawing = (
        f'<w:r><w:drawing>'
        f'<wp:inline distT="0" distB="0" distL="0" distR="0">'
        f'<wp:extent cx="{cx}" cy="{cy}"/>'
        f'<wp:docPr id="{img_id}" name="Figure {img_id}"/>'
        f'<wp:cNvGraphicFramePr><a:graphicFrameLocks noChangeAspect="1"/></wp:cNvGraphicFramePr>'
        f'<a:graphic><a:graphicData uri="http://schemas.openxmlformats.org/drawingml/2006/picture">'
        f'<pic:pic>'
        f'<pic:nvPicPr><pic:cNvPr id="{img_id}" name="{xesc(png_path.name)}"/><pic:cNvPicPr/></pic:nvPicPr>'
        f'<pic:blipFill><a:blip r:embed="{rid}"/><a:stretch><a:fillRect/></a:stretch></pic:blipFill>'
        f'<pic:spPr><a:xfrm><a:off x="0" y="0"/><a:ext cx="{cx}" cy="{cy}"/></a:xfrm>'
        f'<a:prstGeom prst="rect"><a:avLst/></a:prstGeom></pic:spPr>'
        f'</pic:pic></a:graphicData></a:graphic>'
        f'</wp:inline></w:drawing></w:r>'
    )
    img_p = p_xml(drawing, before=100, after=40, line=240, align="center", keep_next=True)
    cap_p = p_xml(inline_runs(caption, sz=20), before=0, after=140, line=240, align="both")
    return img_p + cap_p


def build_docx():
    lines = MD_PATH.read_text(encoding="utf-8").splitlines()
    equations = build_equations()

    # Figures numbered strictly in order of appearance in manuscript (Fig 1 = Screening, Fig 2 = Framework)
    figures_spec = {
        "[[FIGURE_2]]": (
            FIG_DIR / "fig2_local_data_screening.png",
            "**Figure 1.** Empirical screening of local open reference archives: (a) cleaned WGS84 Bangladesh CHA landslide inventory (n = 730) and UNOSAT May–June 2017 footprints; (b) district breakdown highlighting the June 2017 monsoon event; (c) failure mechanism distribution; and (d) EOS-RS December 2021 flood polygon counts across candidate Malaysian catchments.",
        ),
        "[[FIGURE_1]]": (
            FIG_DIR / "fig1_comparative_gee_framework.png",
            "**Figure 2.** Six-stage comparative Google Earth Engine (GEE) framework integrating open Earth-observation inputs, two-tier landslide susceptibility, MERIT Hydro drainage connectivity, same-orbit Sentinel-1 flood mapping, five-class Potential Cascading-Hazard Zonation (PCHZ), and cross-country transferability evaluation.",
        ),
        "[[FIGURE_3]]": (
            FIG_DIR / "fig3_gee_comparative_results.png",
            "**Figure 3.** Stage 1–6 comparative GEE results (v2 calibrated): (a) CHIRPS and GPM IMERG hydro-meteorological drivers; (b) inventory-free Tier A MCI versus inventory-calibrated Tier B Random Forest AUC-ROC; (c) non-background PCHZ area composition (% of AOI); and (d) empirical landslide capture rate and spatial enrichment ratio.",
        ),
        "[[FIGURE_5]]": (
            FIG_DIR / "fig5_daily_rainfall_hydrographs.png",
            "**Figure 4.** Daily catchment-mean CHIRPS rainfall hydrographs and cumulative rainfall curves over the 30-day pre-conditioning period and target event window: (a) Hulu Langat and Langat River Basin, Malaysia (16 November–23 December 2021; 172.3 mm three-day core burst); and (b) Chattogram–Rangamati–Bandarban CHA corridor, Bangladesh (12 May–18 June 2017; double-peak Cyclone Mora and 12–13 June monsoon regime).",
        ),
        "[[FIGURE_6]]": (
            FIG_DIR / "fig6_spatial_hazard_maps.png",
            "**Figure 5.** Framed spatial cascading-hazard maps under the v2 locally tuned GEE framework overlaid with HydroBASINS divides and top-five ranked coupled cascading-hazard sub-basins (#1–#5): (a) Malaysia five-class PCHZ (30 m, HydroBASINS Level 10); (b) Malaysia continuous CHPI (30 m); (c) Bangladesh five-class PCHZ (60 m, HydroBASINS Level 9); and (d) Bangladesh continuous CHPI (60 m).",
        ),
        "[[FIGURE_4]]": (
            FIG_DIR / "fig4_calibration_ablation_v1_v2.png",
            "**Figure 6.** Methodological calibration ablation comparing baseline v1 (mixed-orbit Otsu and TWI-MCI) against refined v2 (same-orbit dual-VH and slope-gated SPI MCI / RF integration) across (a) Sentinel-1 detected flood area and (b) validation accuracy metrics.",
        ),
    }

    media_entries = []
    fig_rids = {}
    for idx, (token, (fpath, _)) in enumerate(figures_spec.items(), start=1):
        rid = f"rIdImg{idx}"
        fig_rids[token] = (rid, idx, fpath)
        media_entries.append((rid, f"media/{fpath.name}", fpath))

    body_parts = []
    i = 0
    n = len(lines)
    in_references = False
    in_data_avail = False

    while i < n:
        ln = lines[i].rstrip()
        stripped = ln.strip()

        if not stripped or stripped == "---":
            i += 1
            continue

        # Equation tokens
        if stripped in equations:
            body_parts.append(equations[stripped])
            i += 1
            continue

        # Figure tokens
        if stripped in figures_spec:
            rid, img_id, fpath = fig_rids[stripped]
            body_parts.append(make_figure_xml(rid, img_id, fpath, figures_spec[stripped][1]))
            i += 1
            continue

        # Title (# ...)
        if ln.startswith("# "):
            title_txt = ln[2:].strip()
            body_parts.append(
                p_xml(inline_runs(title_txt, sz=28, force_bold=True), before=0, after=120, line=280, align="center")
            )
            body_parts.append(
                p_xml(inline_runs("[Author Name(s) and Institutional Affiliation(s)]", sz=22, force_italic=True),
                      before=0, after=220, line=260, align="center")
            )
            i += 1
            continue

        # Heading 2 (## ...)
        if ln.startswith("## "):
            h2 = ln[3:].strip()
            in_references = (h2.lower() == "references")
            in_data_avail = ("data and code" in h2.lower())
            body_parts.append(
                p_xml(inline_runs(h2, sz=24, force_bold=True), before=220, after=100, line=260, keep_next=True)
            )
            i += 1
            continue

        # Heading 3 (### ...)
        if ln.startswith("### "):
            h3 = ln[4:].strip()
            body_parts.append(
                p_xml(inline_runs(h3, sz=22, force_bold=True), before=160, after=80, line=260, keep_next=True)
            )
            i += 1
            continue

        # Heading 4 (#### ...)
        if ln.startswith("#### "):
            h4 = ln[5:].strip()
            body_parts.append(
                p_xml(inline_runs(h4, sz=22, force_italic=True), before=140, after=60, line=260, keep_next=True)
            )
            i += 1
            continue

        # Markdown Table
        if stripped.startswith("|") and i + 1 < n and re.match(r"^\s*\|[\s:\-|]+\|\s*$", lines[i + 1]):
            headers = [c.strip() for c in stripped.strip("|").split("|")]
            i += 2
            rows = []
            while i < n and lines[i].strip().startswith("|"):
                rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            body_parts.append(make_booktabs_table_xml(headers, rows))
            continue

        # References (hanging indent APA style, no bullet dots)
        if ln.startswith("- ") and in_references:
            ref_txt = ln[2:].strip()
            body_parts.append(
                p_xml(inline_runs(ref_txt, sz=20), before=0, after=80, line=260, align="left", left_ind=540, hanging=540)
            )
            i += 1
            continue

        # Regular bullet list (if any)
        if ln.startswith("- "):
            body_parts.append(
                p_xml(inline_runs("•  " + ln[2:].strip(), sz=22), before=20, after=80, line=276, left_ind=360, hanging=180)
            )
            i += 1
            continue

        # Normal paragraph / Table caption
        is_tbl_caption = stripped.startswith("**Table ")
        body_parts.append(
            p_xml(
                inline_runs(stripped, sz=(20 if is_tbl_caption else 22)),
                before=(140 if is_tbl_caption else 0),
                after=(60 if is_tbl_caption else 120),
                line=(240 if is_tbl_caption else 288),
                align=("left" if (is_tbl_caption or in_data_avail) else "both"),
                keep_next=is_tbl_caption,
            )
        )
        i += 1

    # Assemble OOXML package
    content_types = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
        '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
        '<Default Extension="xml" ContentType="application/xml"/>'
        '<Default Extension="png" ContentType="image/png"/>'
        '<Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/>'
        '<Override PartName="/word/styles.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.styles+xml"/>'
        '<Override PartName="/word/footer1.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footer+xml"/>'
        '</Types>'
    )

    root_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        '<Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/>'
        '</Relationships>'
    )

    doc_rels_items = [
        '<Relationship Id="rIdStyles" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/styles" Target="styles.xml"/>',
        '<Relationship Id="rIdFooter" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footer" Target="footer1.xml"/>',
    ]
    for rid, target, _ in media_entries:
        doc_rels_items.append(
            f'<Relationship Id="{rid}" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/image" Target="{target}"/>'
        )
    doc_rels = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">'
        + "".join(doc_rels_items)
        + "</Relationships>"
    )

    styles_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:styles xmlns:w="{W_NS}">'
        '<w:docDefaults><w:rPrDefault><w:rPr>'
        f'<w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}" w:cs="{FONT}"/>'
        f'<w:sz w:val="22"/><w:szCs w:val="22"/><w:color w:val="{BLACK}"/>'
        '</w:rPr></w:rPrDefault></w:docDefaults>'
        '</w:styles>'
    )

    footer_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:ftr xmlns:w="{W_NS}">'
        '<w:p><w:pPr><w:jc w:val="center"/></w:pPr>'
        '<w:r><w:fldChar w:fldCharType="begin"/></w:r>'
        '<w:r><w:instrText xml:space="preserve"> PAGE </w:instrText></w:r>'
        '<w:r><w:fldChar w:fldCharType="separate"/></w:r>'
        f'<w:r><w:rPr><w:rFonts w:ascii="{FONT}" w:hAnsi="{FONT}"/><w:sz w:val="20"/><w:color w:val="{BLACK}"/></w:rPr><w:t>1</w:t></w:r>'
        '<w:r><w:fldChar w:fldCharType="end"/></w:r>'
        '</w:p></w:ftr>'
    )

    # Standard 1-inch margins all around (1440 twips)
    sect_pr = (
        '<w:sectPr>'
        '<w:footerReference w:type="default" r:id="rIdFooter"/>'
        '<w:pgSz w:w="12240" w:h="15840"/>'
        '<w:pgMar w:top="1440" w:right="1440" w:bottom="1440" w:left="1440" w:header="720" w:footer="720" w:gutter="0"/>'
        '</w:sectPr>'
    )

    document_xml = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>'
        f'<w:document xmlns:w="{W_NS}" xmlns:m="{M_NS}" xmlns:r="{R_NS}" xmlns:wp="{WP_NS}" xmlns:a="{A_NS}" xmlns:pic="{PIC_NS}">'
        f'<w:body>{"".join(body_parts)}{sect_pr}</w:body></w:document>'
    )

    with zipfile.ZipFile(DOCX_OUT, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", content_types)
        zf.writestr("_rels/.rels", root_rels)
        zf.writestr("word/_rels/document.xml.rels", doc_rels)
        zf.writestr("word/styles.xml", styles_xml)
        zf.writestr("word/footer1.xml", footer_xml)
        zf.writestr("word/document.xml", document_xml)
        for _, target, fpath in media_entries:
            zf.writestr(f"word/{target}", fpath.read_bytes())

    print(f"Built classic academic Word manuscript: {DOCX_OUT} ({DOCX_OUT.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    build_docx()
