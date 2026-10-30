"""Typography, palettes, and native Word element styling for documents."""

from __future__ import annotations

from typing import Any, cast

from docx.document import Document as DocxDocument
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

PRIMARY_FONT = "Arial"
CODE_FONT = "Courier New"
LINK_COLOR = "2563EB"
MUTED_COLOR = RGBColor(0x64, 0x74, 0x8B)
TEXT_COLOR = RGBColor(0x1E, 0x29, 0x3B)
TITLE_COLOR = RGBColor(0x0F, 0x17, 0x2A)

# Shading colors
SHADE_CODE = "F8FAFC"
SHADE_TABLE_HEADER = "F1F5F9"
SHADE_TABLE_ALT = "F8FAFC"

CALLOUT_CONFIGS = {
    "info": {"fill": "EFF6FF", "border": "3B82F6", "label": "Note"},
    "tip": {"fill": "F0FDF4", "border": "22C55E", "label": "Tip"},
    "warning": {"fill": "FFFBEB", "border": "F59E0B", "label": "Warning"},
    "caution": {"fill": "FEF2F2", "border": "EF4444", "label": "Caution"},
    "important": {"fill": "F5F3FF", "border": "8B5CF6", "label": "Important"},
}

_AFTER_SHD_PPR = (
    "w:tabs", "w:suppressAutoHyphens", "w:kinsoku", "w:wordWrap", "w:overflowPunct",
    "w:topLinePunct", "w:autoSpaceDE", "w:autoSpaceDN", "w:bidi", "w:adjustRightInd",
    "w:snapToGrid", "w:spacing", "w:ind", "w:contextualSpacing", "w:mirrorIndents",
    "w:suppressOverlap", "w:jc", "w:textDirection", "w:textAlignment",
    "w:textboxTightWrap", "w:outlineLvl", "w:divId", "w:cnfStyle", "w:rPr",
    "w:sectPr", "w:pPrChange",
)
_AFTER_SHD_TCPR = (
    "w:noWrap", "w:tcMar", "w:textDirection", "w:tcFitText", "w:vAlign",
    "w:hideMark", "w:headers", "w:cellIns", "w:cellDel", "w:cellMerge", "w:tcPrChange",
)


def apply_shading(element: Any, fill_hex: str, *, cell: bool = False) -> None:
    """Apply background color to paragraph or table cell properties."""
    shading = OxmlElement("w:shd")
    shading.set(qn("w:val"), "clear")
    shading.set(qn("w:color"), "auto")
    shading.set(qn("w:fill"), fill_hex.lstrip("#"))
    element.insert_element_before(shading, *(_AFTER_SHD_TCPR if cell else _AFTER_SHD_PPR))


def apply_callout_border(paragraph: Any, border_color_hex: str = "3B82F6") -> None:
    """Add a left accent border to a callout paragraph."""
    pPr = paragraph._p.get_or_add_pPr()
    pBdr = OxmlElement("w:pBdr")
    left = OxmlElement("w:left")
    left.set(qn("w:val"), "single")
    left.set(qn("w:sz"), "24")  # 3 pt width
    left.set(qn("w:space"), "10")
    left.set(qn("w:color"), border_color_hex.lstrip("#"))
    pBdr.append(left)
    pPr.append(pBdr)


def add_page_number_field(paragraph: Any, *, include_total: bool = False) -> None:
    """Add dynamic Word page numbering field."""
    run = paragraph.add_run("Page ")
    run.font.size = Pt(9)
    run.font.color.rgb = MUTED_COLOR

    # PAGE field
    p_run = paragraph.add_run()
    p_run.font.size = Pt(9)
    p_run.font.color.rgb = MUTED_COLOR
    fld_b = OxmlElement("w:fldChar")
    fld_b.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = "PAGE"
    fld_s = OxmlElement("w:fldChar")
    fld_s.set(qn("w:fldCharType"), "separate")
    fld_e = OxmlElement("w:fldChar")
    fld_e.set(qn("w:fldCharType"), "end")
    p_run._r.extend([fld_b, instr, fld_s, fld_e])

    if include_total:
        of_run = paragraph.add_run(" of ")
        of_run.font.size = Pt(9)
        of_run.font.color.rgb = MUTED_COLOR

        t_run = paragraph.add_run()
        t_run.font.size = Pt(9)
        t_run.font.color.rgb = MUTED_COLOR
        fld_b2 = OxmlElement("w:fldChar")
        fld_b2.set(qn("w:fldCharType"), "begin")
        instr2 = OxmlElement("w:instrText")
        instr2.set(qn("xml:space"), "preserve")
        instr2.text = "NUMPAGES"
        fld_s2 = OxmlElement("w:fldChar")
        fld_s2.set(qn("w:fldCharType"), "separate")
        fld_e2 = OxmlElement("w:fldChar")
        fld_e2.set(qn("w:fldCharType"), "end")
        t_run._r.extend([fld_b2, instr2, fld_s2, fld_e2])


def add_table_of_contents_field(paragraph: Any) -> None:
    """Insert a native Word Table of Contents field code."""
    run = paragraph.add_run()
    fld1 = OxmlElement("w:fldChar")
    fld1.set(qn("w:fldCharType"), "begin")
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = 'TOC \\o "1-3" \\h \\z \\u'
    fld2 = OxmlElement("w:fldChar")
    fld2.set(qn("w:fldCharType"), "separate")
    fld3 = OxmlElement("w:fldChar")
    fld3.set(qn("w:fldCharType"), "end")
    run._r.extend([fld1, instr, fld2, fld3])


def setup_document_styles(doc: DocxDocument) -> None:
    """Configure base typography, spacing, and heading styles."""
    # 1-inch margins on all sections
    for section in doc.sections:
        section.top_margin = Inches(1.0)
        section.bottom_margin = Inches(1.0)
        section.left_margin = Inches(1.0)
        section.right_margin = Inches(1.0)
        section.page_width = Inches(8.5)
        section.page_height = Inches(11.0)

    # Normal Style. python-docx types styles as BaseStyle, which does not
    # declare font/paragraph_format even though every concrete style has them.
    normal = cast(Any, doc.styles["Normal"])
    normal.font.name = PRIMARY_FONT
    normal.font.size = Pt(11)
    normal.font.color.rgb = TEXT_COLOR
    normal.paragraph_format.line_spacing = 1.15
    normal.paragraph_format.space_after = Pt(5)
    normal.paragraph_format.widow_control = True


def style_table(table: Any, *, zebra: bool = True) -> None:
    """Format a table with repeating headers, cantSplit, clean borders, and padding."""
    table.style = "Table Grid"
    table.autofit = False

    # Subtle horizontal borders only
    tblPr = table._tbl.tblPr
    tblBorders = OxmlElement("w:tblBorders")
    for b_name in ("top", "bottom", "insideH"):
        border = OxmlElement(f"w:{b_name}")
        border.set(qn("w:val"), "single")
        border.set(qn("w:sz"), "6")  # 0.75 pt
        border.set(qn("w:space"), "0")
        border.set(qn("w:color"), "CBD5E1")
        tblBorders.append(border)
    for b_name in ("left", "right", "insideV"):
        border = OxmlElement(f"w:{b_name}")
        border.set(qn("w:val"), "none")
        tblBorders.append(border)
    tblPr.append(tblBorders)

    # Table header row
    if table.rows:
        header_tr = table.rows[0]._tr.get_or_add_trPr()
        header_tr.append(OxmlElement("w:tblHeader"))

    # Every row: cantSplit
    for row_idx, row in enumerate(table.rows):
        trPr = row._tr.get_or_add_trPr()
        trPr.append(OxmlElement("w:cantSplit"))

        is_header = row_idx == 0
        is_even = row_idx % 2 == 0

        for cell in row.cells:
            tcPr = cell._tc.get_or_add_tcPr()

            # Padding: top 5pt, bottom 5pt, left 8pt, right 8pt (in dxa: 1pt = 20 dxa)
            tcMar = OxmlElement("w:tcMar")
            for side, dxa_val in (("top", 100), ("bottom", 100), ("left", 160), ("right", 160)):
                node = OxmlElement(f"w:{side}")
                node.set(qn("w:w"), str(dxa_val))
                node.set(qn("w:type"), "dxa")
                tcMar.append(node)
            tcPr.append(tcMar)

            if is_header:
                apply_shading(tcPr, SHADE_TABLE_HEADER, cell=True)
            elif zebra and not is_even:
                apply_shading(tcPr, SHADE_TABLE_ALT, cell=True)
