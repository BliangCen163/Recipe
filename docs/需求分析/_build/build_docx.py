# -*- coding: utf-8 -*-
"""Build the Word version of the requirements analysis from the Markdown source.

Usage:
    python build_docx.py [page-map.json] [output.docx]

The Markdown source uses ordinary Markdown plus three HTML-comment directives:
    <!-- table: caption | widths=cm,cm,... | font=8.5 -->
    <!-- figure: path | caption | width_cm -->
    <!-- pagebreak -->
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_CELL_VERTICAL_ALIGNMENT, WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING, WD_TAB_ALIGNMENT, WD_TAB_LEADER
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
MD_PATH = ROOT / "404菜谱_需求分析_V2.0.md"
DEFAULT_OUT = ROOT / "404菜谱_需求分析_V2.0.docx"

# ---------- design tokens ----------
INK = "263142"
BODY = "222831"
MUTED = "5E6A79"
SOFT = "8793A2"
ACCENT = "AE462B"
ACCENT_DARK = "8D3923"
PAPER = "FAF8F4"
WARM = "FBF2ED"
RULE = "D9DEE6"
HEADER_FILL = "263142"
GROUP_FILL = "E8EDF2"
ZEBRA_FILL = "FAF9F6"

BODY_EA = "宋体"
BODY_ASCII = "Times New Roman"
HEAD_EA = "微软雅黑"
HEAD_ASCII = "Arial"
CODE_ASCII = "Consolas"

CONTENT_WIDTH_CM = 16.0
BREAK_BEFORE = {"4 非功能需求", "8 需求验收与追踪"}


def rgb(hex_value: str) -> RGBColor:
    return RGBColor.from_string(hex_value)


PPR_ORDER = [
    "pStyle", "keepNext", "keepLines", "pageBreakBefore", "framePr", "widowControl", "numPr",
    "suppressLineNumbers", "pBdr", "shd", "tabs", "suppressAutoHyphens", "kinsoku", "wordWrap",
    "overflowPunct", "topLinePunct", "autoSpaceDE", "autoSpaceDN", "bidi", "adjustRightInd",
    "snapToGrid", "spacing", "ind", "contextualSpacing", "mirrorIndents", "suppressOverlap", "jc",
    "textDirection", "textAlignment", "textboxTightWrap", "outlineLvl", "divId", "cnfStyle", "rPr",
    "sectPr", "pPrChange",
]
TBLPR_ORDER = [
    "tblStyle", "tblpPr", "tblOverlap", "bidiVisual", "tblStyleRowBandSize", "tblStyleColBandSize",
    "tblW", "jc", "tblCellSpacing", "tblInd", "tblBorders", "shd", "tblLayout", "tblCellMar",
    "tblLook", "tblCaption", "tblDescription",
]
TCPR_ORDER = [
    "cnfStyle", "tcW", "gridSpan", "hMerge", "vMerge", "tcBorders", "shd", "noWrap", "tcMar",
    "textDirection", "tcFitText", "vAlign", "hideMark", "headers", "cellIns", "cellDel", "cellMerge",
    "tcPrChange",
]
RPR_ORDER = [
    "rStyle", "rFonts", "b", "bCs", "i", "iCs", "caps", "smallCaps", "strike", "dstrike", "outline",
    "shadow", "emboss", "imprint", "noProof", "snapToGrid", "vanish", "webHidden", "color", "spacing",
    "w", "kern", "position", "sz", "szCs", "highlight", "u", "effect", "bdr", "shd", "fitText",
    "vertAlign", "rtl", "cs", "em", "lang", "eastAsianLayout", "specVanish", "oMath",
]
SECTPR_ORDER = [
    "footnotePr", "endnotePr", "type", "pgSz", "pgMar", "paperSrc", "pgBorders", "lnNumType",
    "pgNumType", "cols", "formProt", "vAlign", "noEndnote", "titlePg", "textDirection", "bidi",
    "rtlGutter", "docGrid", "printerSettings", "sectPrChange",
]


def insert_ordered(parent, el, order):
    """Insert a WordprocessingML child in schema order (helps Word open without repair)."""
    local = el.tag.split("}")[-1]
    if local not in order:
        parent.append(el)
        return el
    new_idx = order.index(local)
    for child in list(parent):
        child_local = child.tag.split("}")[-1]
        if child_local in order and order.index(child_local) > new_idx:
            parent.insert(list(parent).index(child), el)
            return el
    parent.append(el)
    return el


def set_run(run, size=10.5, east=BODY_EA, ascii_font=BODY_ASCII, color=BODY, bold=None, italic=None):
    run.font.name = ascii_font
    run.font.size = Pt(size)
    run.font.color.rgb = rgb(color)
    if bold is not None:
        run.font.bold = bold
    if italic is not None:
        run.font.italic = italic
    rpr = run._element.get_or_add_rPr()
    rpr.rFonts.set(qn("w:eastAsia"), east)
    rpr.rFonts.set(qn("w:ascii"), ascii_font)
    rpr.rFonts.set(qn("w:hAnsi"), ascii_font)
    return run


def add_runs(paragraph, text: str, *, size=10.5, color=BODY, east=BODY_EA, ascii_font=BODY_ASCII,
             bold=False, code_color="364758"):
    """Add inline runs, understanding **bold** and `code`."""
    def add_plain(value, is_bold):
        for sub in re.split(r"(`[^`]+`)", value):
            if not sub:
                continue
            if sub.startswith("`") and sub.endswith("`") and len(sub) >= 2:
                run = paragraph.add_run(sub[1:-1])
                set_run(run, size=max(7.0, round(size * 0.93, 1)), east=east, ascii_font=CODE_ASCII,
                        color=code_color, bold=is_bold)
            else:
                run = paragraph.add_run(sub)
                set_run(run, size=size, east=east, ascii_font=ascii_font, color=color, bold=is_bold)

    token_re = re.compile(r"(\*\*.+?\*\*|`[^`]+`)")
    for token in token_re.split(text):
        if not token:
            continue
        if token.startswith("**") and token.endswith("**") and len(token) >= 4:
            add_plain(token[2:-2], True)
        elif token.startswith("`") and token.endswith("`") and len(token) >= 2:
            run = paragraph.add_run(token[1:-1])
            set_run(run, size=max(7.0, round(size * 0.93, 1)), east=east, ascii_font=CODE_ASCII,
                    color=code_color, bold=bold)
        else:
            add_plain(token, bold)
    return paragraph


def set_paragraph_border(paragraph, *, top=None, bottom=None, left=None, right=None):
    p_pr = paragraph._p.get_or_add_pPr()
    p_bdr = p_pr.find(qn("w:pBdr"))
    if p_bdr is None:
        p_bdr = OxmlElement("w:pBdr")
        insert_ordered(p_pr, p_bdr, PPR_ORDER)
    for edge, spec in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        if not spec:
            continue
        color, sz, space = spec
        el = OxmlElement(f"w:{edge}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), str(space))
        el.set(qn("w:color"), color)
        p_bdr.append(el)


def shade_cell(cell, fill: str):
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = tc_pr.find(qn("w:shd"))
    if shd is None:
        shd = OxmlElement("w:shd")
        insert_ordered(tc_pr, shd, TCPR_ORDER)
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)


def set_cell_margins(cell, top=55, bottom=55, left=85, right=85):
    tc_pr = cell._tc.get_or_add_tcPr()
    tc_mar = tc_pr.find(qn("w:tcMar"))
    if tc_mar is None:
        tc_mar = OxmlElement("w:tcMar")
        insert_ordered(tc_pr, tc_mar, TCPR_ORDER)
    for tag, val in (("top", top), ("left", left), ("bottom", bottom), ("right", right)):
        el = tc_mar.find(qn(f"w:{tag}"))
        if el is None:
            el = OxmlElement(f"w:{tag}")
            tc_mar.append(el)
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")


def set_table_borders(table, color=RULE, sz=4):
    tbl_pr = table._tbl.tblPr
    borders = tbl_pr.find(qn("w:tblBorders"))
    if borders is None:
        borders = OxmlElement("w:tblBorders")
        insert_ordered(tbl_pr, borders, TBLPR_ORDER)
    for edge in ("top", "left", "bottom", "right", "insideH", "insideV"):
        el = borders.find(qn(f"w:{edge}"))
        if el is None:
            el = OxmlElement(f"w:{edge}")
            borders.append(el)
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), str(sz))
        el.set(qn("w:space"), "0")
        el.set(qn("w:color"), color)


def set_table_layout_fixed(table, widths_cm):
    tbl_pr = table._tbl.tblPr
    layout = tbl_pr.find(qn("w:tblLayout"))
    if layout is None:
        layout = OxmlElement("w:tblLayout")
        insert_ordered(tbl_pr, layout, TBLPR_ORDER)
    layout.set(qn("w:type"), "fixed")
    tbl_w = tbl_pr.find(qn("w:tblW"))
    if tbl_w is None:
        tbl_w = OxmlElement("w:tblW")
        tbl_pr.append(tbl_w)
    tbl_w.set(qn("w:w"), str(int(round(sum(widths_cm) * 567))))
    tbl_w.set(qn("w:type"), "dxa")
    grid = table._tbl.tblGrid
    grid_cols = grid.findall(qn("w:gridCol"))
    for col, width in zip(grid_cols, widths_cm):
        col.set(qn("w:w"), str(int(round(width * 567))))


def set_row_props(row, *, header=False, cant_split=True):
    tr_pr = row._tr.get_or_add_trPr()
    if cant_split:
        el = OxmlElement("w:cantSplit")
        tr_pr.append(el)
    if header:
        el = OxmlElement("w:tblHeader")
        tr_pr.append(el)


def add_page_number_field(paragraph, size=9.0):
    def make_run():
        r = paragraph.add_run()
        set_run(r, size=size, east=HEAD_EA, ascii_font=HEAD_ASCII, color=MUTED)
        return r

    r1 = make_run()
    fld_begin = OxmlElement("w:fldChar")
    fld_begin.set(qn("w:fldCharType"), "begin")
    r1._r.append(fld_begin)

    r2 = make_run()
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = " PAGE "
    r2._r.append(instr)

    r3 = make_run()
    fld_sep = OxmlElement("w:fldChar")
    fld_sep.set(qn("w:fldCharType"), "separate")
    r3._r.append(fld_sep)
    t = OxmlElement("w:t")
    t.text = "1"
    r3._r.append(t)

    r4 = make_run()
    fld_end = OxmlElement("w:fldChar")
    fld_end.set(qn("w:fldCharType"), "end")
    r4._r.append(fld_end)


# ---------- markdown parsing ----------

def split_row(line: str):
    s = line.strip()
    if s.startswith("|"):
        s = s[1:]
    if s.endswith("|"):
        s = s[:-1]
    return [c.strip() for c in s.split("|")]


def is_separator(cells):
    return all(re.fullmatch(r":?-{2,}:?", c.strip()) for c in cells)


def parse_blocks(md_text: str):
    lines = md_text.splitlines()
    # skip the visible Markdown title and front-matter blockquote
    start = next(i for i, l in enumerate(lines) if l.startswith("## "))
    i = start
    blocks = []
    meta = None
    while i < len(lines):
        raw = lines[i]
        line = raw.strip()
        if not line:
            i += 1
            continue
        if line.startswith("<!--"):
            if line.startswith("<!-- table:"):
                body = re.match(r"<!--\s*table:\s*(.*?)\s*-->", line).group(1)
                caption, rest = body.split("|", 1)
                widths_part, font_part = rest.split("|", 1)
                widths = [float(v) for v in widths_part.replace("widths=", "").split(",")]
                font = float(font_part.replace("font=", "").strip())
                meta = {"kind": "table", "caption": caption.strip(), "widths": widths, "font": font}
            elif line.startswith("<!-- figure:"):
                body = re.match(r"<!--\s*figure:\s*(.*?)\s*-->", line).group(1)
                path, caption, width = [s.strip() for s in body.split("|", 2)]
                meta = {"kind": "figure", "path": path, "caption": caption, "width": float(width)}
            elif line.lower().startswith("<!-- pagebreak"):
                blocks.append(("pagebreak",))
            i += 1
            continue
        m = re.match(r"^(#{2,4})\s+(.*)$", line)
        if m:
            level = len(m.group(1)) - 1  # ## -> 1, ### -> 2, #### -> 3
            blocks.append(("heading", level, m.group(2).strip()))
            i += 1
            continue
        if line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].strip().startswith("|"):
                cells = split_row(lines[i])
                if not is_separator(cells):
                    rows.append(cells)
                i += 1
            if not meta or meta.get("kind") != "table":
                raise ValueError("table without caption metadata")
            blocks.append(("table", meta, rows))
            meta = None
            continue
        if line.startswith("!["):
            m = re.match(r"^!\[(.*?)\]\((.*?)\)$", line)
            if not m:
                raise ValueError(f"bad image syntax: {line}")
            if not meta or meta.get("kind") != "figure":
                raise ValueError("figure without metadata")
            blocks.append(("figure", meta))
            meta = None
            i += 1
            continue
        if line.startswith(">"):
            parts = []
            while i < len(lines) and lines[i].strip().startswith(">"):
                parts.append(lines[i].strip()[1:].strip())
                i += 1
            blocks.append(("callout", " ".join(parts)))
            continue
        if line.startswith("- "):
            while i < len(lines) and lines[i].strip().startswith("- "):
                blocks.append(("bullet", lines[i].strip()[2:].strip()))
                i += 1
            continue
        m = re.match(r"^(\d+)\.\s+(.*)$", line)
        if m:
            while i < len(lines):
                m2 = re.match(r"^(\d+)\.\s+(.*)$", lines[i].strip())
                if not m2:
                    break
                blocks.append(("numbered", m2.group(1), m2.group(2).strip()))
                i += 1
            continue
        # ordinary paragraph (one source line = one paragraph)
        blocks.append(("p", line))
        i += 1
    return blocks


# ---------- styles and layout ----------

def style_setup(doc: Document):
    styles = doc.styles
    normal = styles["Normal"]
    normal.font.name = BODY_ASCII
    normal.font.size = Pt(10.5)
    normal.font.color.rgb = rgb(BODY)
    rpr = normal.element.get_or_add_rPr()
    rpr.rFonts.set(qn("w:eastAsia"), BODY_EA)
    rpr.rFonts.set(qn("w:ascii"), BODY_ASCII)
    rpr.rFonts.set(qn("w:hAnsi"), BODY_ASCII)
    pf = normal.paragraph_format
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(3)
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY

    for name, size, before, after in (("Heading 1", 16, 16, 10), ("Heading 2", 12.5, 10, 4), ("Heading 3", 11, 8, 3)):
        st = styles[name]
        st.font.name = HEAD_ASCII
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = rgb(INK)
        srpr = st.element.get_or_add_rPr()
        srpr.rFonts.set(qn("w:eastAsia"), HEAD_EA)
        srpr.rFonts.set(qn("w:ascii"), HEAD_ASCII)
        srpr.rFonts.set(qn("w:hAnsi"), HEAD_ASCII)
        spf = st.paragraph_format
        spf.space_before = Pt(before)
        spf.space_after = Pt(after)
        spf.line_spacing = 1.25
        spf.keep_with_next = True
        spf.alignment = WD_ALIGN_PARAGRAPH.LEFT


def set_section_layout(section):
    section.page_width = Cm(21.0)
    section.page_height = Cm(29.7)
    section.top_margin = Cm(2.45)
    section.bottom_margin = Cm(2.2)
    section.left_margin = Cm(2.6)
    section.right_margin = Cm(2.4)
    section.header_distance = Cm(1.15)
    section.footer_distance = Cm(1.15)


def add_bottom_border(paragraph, color=RULE, sz=6, space=4):
    set_paragraph_border(paragraph, bottom=(color, sz, space))


def add_cover(doc: Document):
    def centered_para(text, *, size, bold=False, color=INK, east=HEAD_EA, ascii_font=HEAD_ASCII,
                      before=0, after=0, spacing=None):
        p = doc.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        pf = p.paragraph_format
        pf.first_line_indent = Pt(0)
        pf.space_before = Pt(before)
        pf.space_after = Pt(after)
        pf.line_spacing = 1.0
        r = p.add_run(text)
        set_run(r, size=size, east=east, ascii_font=ascii_font, color=color, bold=bold)
        if spacing is not None:
            rpr = r._element.get_or_add_rPr()
            spacing_el = OxmlElement("w:spacing")
            spacing_el.set(qn("w:val"), str(spacing))
            insert_ordered(rpr, spacing_el, RPR_ORDER)
        return p

    centered_para("毕业设计前期论证 · 专题文档", size=10.5, color=MUTED, before=108, after=36, spacing=36)
    centered_para("404菜谱", size=44, bold=True, color=INK, after=8, spacing=50)
    centered_para("需求分析", size=30, bold=True, color=ACCENT_DARK, after=20, spacing=90)

    # short accent rule, centered by narrow paragraph
    p_rule = doc.add_paragraph()
    p_rule.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p_rule.paragraph_format
    pf.left_indent = Cm(7.15)
    pf.right_indent = Cm(7.15)
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(22)
    pf.line_spacing = 1.0
    add_bottom_border(p_rule, color=ACCENT, sz=18, space=1)

    centered_para("AI 智能菜谱助手微信小程序", size=14, color=MUTED, after=146)

    meta_rows = [
        ("文档版本", "V2.0（依据当前源码重新编制）"),
        ("编制日期", "2026 年 12 月 28 日"),
        ("适用阶段", "需求评审 · 详细设计 · 测试验收"),
    ]
    table = doc.add_table(rows=len(meta_rows), cols=2)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    widths = [2.8, 8.2]
    set_table_layout_fixed(table, widths)
    set_table_borders(table, color=RULE, sz=4)
    for row_idx, (label, value) in enumerate(meta_rows):
        row = table.rows[row_idx]
        for col_idx, text in enumerate((label, value)):
            cell = row.cells[col_idx]
            cell.width = Cm(widths[col_idx])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            p = cell.paragraphs[0]
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.space_after = Pt(4)
            p.paragraph_format.space_before = Pt(4)
            p.paragraph_format.line_spacing = 1.3
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT if col_idx == 0 else WD_ALIGN_PARAGRAPH.LEFT
            r = p.add_run(text)
            set_run(r, size=10, east=HEAD_EA, ascii_font=HEAD_ASCII, color=MUTED if col_idx == 0 else INK,
                    bold=False)

    p_note = doc.add_paragraph()
    p_note.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p_note.paragraph_format.first_line_indent = Pt(0)
    p_note.paragraph_format.space_before = Pt(78)
    p_note.paragraph_format.line_spacing = 1.4
    r = p_note.add_run("本稿为需求基线 V2.0，待项目负责人及指导教师确认")
    set_run(r, size=9, east=HEAD_EA, ascii_font=HEAD_ASCII, color=SOFT)


def add_body_header_footer(section):
    section.header.is_linked_to_previous = False
    section.footer.is_linked_to_previous = False

    hp = section.header.paragraphs[0]
    hp.paragraph_format.first_line_indent = Pt(0)
    hp.paragraph_format.space_after = Pt(0)
    hp.paragraph_format.line_spacing = 1.0
    hp.paragraph_format.tab_stops.add_tab_stop(Cm(CONTENT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT)
    r = hp.add_run("404菜谱 · 需求分析")
    set_run(r, size=8.5, east=HEAD_EA, ascii_font=HEAD_ASCII, color=MUTED)
    r = hp.add_run("\tV2.0")
    set_run(r, size=8.5, east=HEAD_EA, ascii_font=HEAD_ASCII, color=MUTED)
    add_bottom_border(hp, color=RULE, sz=6, space=4)

    fp = section.footer.paragraphs[0]
    fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    fp.paragraph_format.first_line_indent = Pt(0)
    fp.paragraph_format.space_before = Pt(0)
    fp.paragraph_format.line_spacing = 1.0
    r = fp.add_run("第 ")
    set_run(r, size=9, east=HEAD_EA, ascii_font=HEAD_ASCII, color=MUTED)
    add_page_number_field(fp)
    r = fp.add_run(" 页")
    set_run(r, size=9, east=HEAD_EA, ascii_font=HEAD_ASCII, color=MUTED)

    # Body pages start numbering at 1
    sect_pr = section._sectPr
    pg_num_type = sect_pr.find(qn("w:pgNumType"))
    if pg_num_type is None:
        pg_num_type = OxmlElement("w:pgNumType")
        insert_ordered(sect_pr, pg_num_type, SECTPR_ORDER)
    pg_num_type.set(qn("w:start"), "1")


def add_toc(doc: Document, entries, page_map):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.paragraph_format.first_line_indent = Pt(0)
    p.paragraph_format.space_before = Pt(14)
    p.paragraph_format.space_after = Pt(4)
    p.paragraph_format.line_spacing = 1.0
    r = p.add_run("目　　录")
    set_run(r, size=20, east=HEAD_EA, ascii_font=HEAD_ASCII, color=INK, bold=True)
    # a short accent line under the title
    p_rule = doc.add_paragraph()
    p_rule.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p_rule.paragraph_format
    pf.left_indent = Cm(7.55)
    pf.right_indent = Cm(7.55)
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(0)
    pf.space_after = Pt(10)
    pf.line_spacing = 1.0
    add_bottom_border(p_rule, color=ACCENT, sz=12, space=1)

    for level, text in entries:
        para = doc.add_paragraph()
        pf = para.paragraph_format
        pf.first_line_indent = Pt(0)
        pf.space_before = Pt(3 if level == 1 else 0)
        pf.space_after = Pt(0)
        pf.line_spacing = 1.12
        pf.left_indent = Cm(0 if level == 1 else 0.65)
        pf.tab_stops.add_tab_stop(Cm(CONTENT_WIDTH_CM), WD_TAB_ALIGNMENT.RIGHT, WD_TAB_LEADER.DOTS)
        r = para.add_run(text)
        set_run(r, size=10.4 if level == 1 else 9.6, east=HEAD_EA, ascii_font=HEAD_ASCII,
                color=INK if level == 1 else BODY, bold=(level == 1))
        page = str(page_map.get(text, "00"))
        r = para.add_run("\t" + page)
        set_run(r, size=9.6 if level == 2 else 10.2, east=HEAD_EA,
                ascii_font=HEAD_ASCII, color=MUTED, bold=(level == 1))
    return


def has_long_code(text: str, limit: int = 22) -> bool:
    """Use ragged-left alignment when a paragraph contains long unbreakable code spans."""
    return any(len(m.group(1)) > limit for m in re.finditer(r"`([^`]+)`", text))


def add_paragraph(doc: Document, text: str):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(21)  # two Chinese characters at 10.5pt
    pf.line_spacing = 1.5
    pf.space_before = Pt(0)
    pf.space_after = Pt(4)
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT if has_long_code(text) else WD_ALIGN_PARAGRAPH.JUSTIFY
    add_runs(p, text, size=10.5)
    return p


def add_bullet(doc: Document, text: str):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.7)
    pf.first_line_indent = Cm(-0.45)
    pf.line_spacing = 1.45
    pf.space_before = Pt(0)
    pf.space_after = Pt(2.5)
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT if has_long_code(text) else WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run("•  ")
    set_run(r, size=10.5, east=BODY_EA, ascii_font=HEAD_ASCII, color=ACCENT_DARK, bold=True)
    add_runs(p, text, size=10.5)
    return p


def add_numbered(doc: Document, number: str, text: str):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.left_indent = Cm(0.78)
    pf.first_line_indent = Cm(-0.55)
    pf.line_spacing = 1.45
    pf.space_before = Pt(0)
    pf.space_after = Pt(2.5)
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT if has_long_code(text) else WD_ALIGN_PARAGRAPH.JUSTIFY
    r = p.add_run(f"{number}.  ")
    set_run(r, size=10.5, east=BODY_EA, ascii_font=HEAD_ASCII, color=ACCENT_DARK, bold=True)
    add_runs(p, text, size=10.5)
    return p


def add_callout(doc: Document, text: str):
    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.left_indent = Cm(0.38)
    pf.right_indent = Cm(0.2)
    pf.space_before = Pt(5)
    pf.space_after = Pt(9)
    pf.line_spacing = 1.45
    pf.alignment = WD_ALIGN_PARAGRAPH.LEFT if has_long_code(text) else WD_ALIGN_PARAGRAPH.JUSTIFY
    p_pr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), WARM)
    insert_ordered(p_pr, shd, PPR_ORDER)
    set_paragraph_border(p, left=(ACCENT, 18, 8), top=("F3E2D8", 4, 2), bottom=("F3E2D8", 4, 2),
                         right=("F3E2D8", 4, 2))
    add_runs(p, text, size=9.6, color="4E3B34")
    return p


def add_caption(doc: Document, caption: str, *, above=False):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.line_spacing = 1.15
    pf.space_before = Pt(3 if above else 4)
    pf.space_after = Pt(4 if above else 9)
    pf.keep_with_next = above
    add_runs(p, caption, size=9.2, east=HEAD_EA, ascii_font=HEAD_ASCII, color="455261", bold=True)
    return p


def add_figure(doc: Document, meta):
    img_path = ROOT / meta["path"]
    if not img_path.exists():
        raise FileNotFoundError(img_path)
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.first_line_indent = Pt(0)
    pf.space_before = Pt(7)
    pf.space_after = Pt(0)
    pf.line_spacing = 1.0
    pf.keep_with_next = True
    run = p.add_run()
    run.add_picture(str(img_path), width=Cm(meta["width"]))
    add_caption(doc, meta["caption"], above=False)


def add_table(doc: Document, meta, rows, table_no_counter):
    if not rows:
        return
    ncols = len(rows[0])
    for r in rows:
        if len(r) != ncols:
            raise ValueError(f"inconsistent table columns in {meta['caption']}: {r}")
    widths = list(meta["widths"])
    if len(widths) != ncols:
        raise ValueError(f"table widths mismatch for {meta['caption']}: {widths} vs {ncols}")
    if abs(sum(widths) - CONTENT_WIDTH_CM) > 0.25:
        raise ValueError(f"table widths sum {sum(widths)} for {meta['caption']}, expected ~{CONTENT_WIDTH_CM}")
    font_size = float(meta.get("font", 8.5))

    if meta.get("caption"):
        add_caption(doc, meta["caption"], above=True)
    table = doc.add_table(rows=0, cols=ncols)
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False
    set_table_borders(table)
    set_table_layout_fixed(table, widths)

    header = rows[0]
    body_rows = rows[1:]
    center_cols = {i for i, h in enumerate(header) if h.strip() in {"编号", "优先级", "依据", "现状"}}

    # header
    cells = table.add_row().cells
    for j, text in enumerate(header):
        cell = cells[j]
        cell.width = Cm(widths[j])
        cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
        set_cell_margins(cell, top=68, bottom=68)
        shade_cell(cell, HEADER_FILL)
        p = cell.paragraphs[0]
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.paragraph_format.first_line_indent = Pt(0)
        p.paragraph_format.line_spacing = 1.12
        p.paragraph_format.space_before = Pt(0)
        p.paragraph_format.space_after = Pt(0)
        add_runs(p, text, size=font_size + 0.25, color="FFFFFF", east=HEAD_EA, ascii_font=HEAD_ASCII, bold=True)
    set_row_props(table.rows[0], header=True, cant_split=True)

    idx_body = 0
    for row_number, row_data in enumerate(body_rows):
        is_group = bool(row_data[0].strip()) and all(not c.strip() for c in row_data[1:])
        row = table.add_row()
        set_row_props(row, header=False, cant_split=True)
        if is_group:
            merged = row.cells[0].merge(row.cells[-1])
            merged.width = Cm(sum(widths))
            shade_cell(merged, GROUP_FILL)
            merged.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(merged, top=46, bottom=46)
            p = merged.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing = 1.1
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            add_runs(p, row_data[0], size=font_size + 0.15, east=HEAD_EA, ascii_font=HEAD_ASCII, color=INK, bold=True)
            continue
        idx_body += 1
        fill = ZEBRA_FILL if idx_body % 2 == 0 else "FFFFFF"
        for j, text in enumerate(row_data):
            cell = row.cells[j]
            cell.width = Cm(widths[j])
            cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER
            set_cell_margins(cell)
            shade_cell(cell, fill)
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER if j in center_cols else WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.first_line_indent = Pt(0)
            p.paragraph_format.line_spacing = 1.16
            p.paragraph_format.space_before = Pt(0)
            p.paragraph_format.space_after = Pt(0)
            if text.strip():
                add_runs(p, text, size=font_size)

    # Keep the short UC two-column tables on one page; long requirement tables may span pages.
    if not meta.get("caption"):
        for row in table.rows[:-1]:
            for cell in row.cells:
                for paragraph in cell.paragraphs:
                    paragraph.paragraph_format.keep_with_next = True

    # small gap after table
    gap = doc.add_paragraph()
    gap.paragraph_format.first_line_indent = Pt(0)
    gap.paragraph_format.space_before = Pt(0)
    gap.paragraph_format.space_after = Pt(0)
    gap.paragraph_format.line_spacing = 1.0
    gap_r = gap.add_run("")
    set_run(gap_r, size=3)
    # tiny height
    gap.paragraph_format.space_after = Pt(1)
    return table


def add_heading(doc: Document, level: int, text: str):
    p = doc.add_heading(text, level=level)
    p.paragraph_format.first_line_indent = Pt(0)
    if level == 1:
        p.paragraph_format.page_break_before = text in BREAK_BEFORE
        add_bottom_border(p, color="D7DCE3", sz=8, space=5)
        p.paragraph_format.space_after = Pt(11)
    return p


def build(docx_out: Path, page_map: dict):
    md_text = MD_PATH.read_text(encoding="utf-8")
    blocks = parse_blocks(md_text)

    doc = Document()
    style_setup(doc)
    set_section_layout(doc.sections[0])
    doc.core_properties.title = "404菜谱需求分析 V2.0"
    doc.core_properties.subject = "AI 智能菜谱助手微信小程序需求分析"
    doc.core_properties.author = "404菜谱项目组"
    doc.core_properties.keywords = "需求分析,微信小程序,AI菜谱,404菜谱"
    doc.core_properties.comments = "依据当前源码与可执行测试重新编制，待确认。"

    # cover (section 1)
    add_cover(doc)

    # front matter: TOC (section 2)
    doc.add_section(WD_SECTION.NEW_PAGE)
    set_section_layout(doc.sections[1])
    doc.sections[1].header.is_linked_to_previous = False
    doc.sections[1].footer.is_linked_to_previous = False
    toc_entries = [(b[1], b[2]) for b in blocks if b[0] == "heading" and b[1] in (1, 2)]
    add_toc(doc, toc_entries, page_map)

    # body (section 3)
    doc.add_section(WD_SECTION.NEW_PAGE)
    set_section_layout(doc.sections[2])
    add_body_header_footer(doc.sections[2])

    figure_no = 0
    table_no = 0
    for block in blocks:
        kind = block[0]
        if kind == "heading":
            add_heading(doc, block[1], block[2])
        elif kind == "p":
            add_paragraph(doc, block[1])
        elif kind == "bullet":
            add_bullet(doc, block[1])
        elif kind == "numbered":
            add_numbered(doc, block[1], block[2])
        elif kind == "callout":
            add_callout(doc, block[1])
        elif kind == "figure":
            add_figure(doc, block[1])
            figure_no += 1
        elif kind == "table":
            add_table(doc, block[1], block[2], table_no)
            table_no += 1
        elif kind == "pagebreak":
            doc.add_page_break()

    docx_out.parent.mkdir(parents=True, exist_ok=True)
    doc.save(str(docx_out))
    print(f"Wrote {docx_out}")
    print(f"Headings: {len(toc_entries)} TOC entries; figures: {figure_no}; tables: {table_no}")


def main():
    args = sys.argv[1:]
    page_map = {}
    out_path = DEFAULT_OUT
    if args:
        p = Path(args[0])
        if p.exists():
            page_map = json.loads(p.read_text(encoding="utf-8"))
        else:
            print(f"warning: page map not found: {p}", file=sys.stderr)
    if len(args) > 1:
        out_path = Path(args[1])
    build(out_path, page_map)


if __name__ == "__main__":
    main()
