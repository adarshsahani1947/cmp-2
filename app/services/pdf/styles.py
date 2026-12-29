"""
AS Institute Portal — ReportLab Typography, Unicode Hindi/English Fonts & Chrome
(`app/services/pdf/styles.py`)
"""

from __future__ import annotations

import os
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, StyleSheet1, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import BaseDocTemplate, Frame, PageTemplate

PDF_COLORS = {
    "primary": colors.HexColor("#0284c7"),
    "primary_dark": colors.HexColor("#0c4a6e"),
    "primary_mid": colors.HexColor("#0369a1"),
    "primary_soft": colors.HexColor("#e0f2fe"),
    "bg_tint": colors.HexColor("#f0f9ff"),
    "secondary": colors.HexColor("#0f766e"),
    "border": colors.HexColor("#bae6fd"),
    "border_subtle": colors.HexColor("#cbd5e1"),
    "text": colors.HexColor("#0f172a"),
    "muted": colors.HexColor("#475569"),
    "success": colors.HexColor("#15803d"),
    "success_bg": colors.HexColor("#dcfce7"),
    "danger": colors.HexColor("#b91c1c"),
    "danger_bg": colors.HexColor("#fee2e2"),
    "warning": colors.HexColor("#b45309"),
    "warning_bg": colors.HexColor("#fef3c7"),
    "office_navy": colors.HexColor("#0f172a"),
    "office_gold": colors.HexColor("#f59e0b"),
    "white": colors.white,
    "zebra": colors.HexColor("#f8fafc"),
}

_FONT_REGISTERED = False
_FONT_REGULAR = "Helvetica"
_FONT_BOLD = "Helvetica-Bold"
_FONT_HAS_DEVANAGARI = False

_UNICODE_FONT_CANDIDATES: Tuple[Tuple[str, str, bool], ...] = (
    # Windows Hindi/Devanagari + Latin pairs
    (r"C:\Windows\Fonts\mangal.ttf", r"C:\Windows\Fonts\mangalb.ttf", True),
    (r"C:\Windows\Fonts\utsaah.ttf", r"C:\Windows\Fonts\utsaahb.ttf", True),
    (r"C:\Windows\Fonts\kokila.ttf", r"C:\Windows\Fonts\kokilab.ttf", True),
    # Linux / macOS Noto Sans Devanagari / DejaVu fallback
    ("/usr/share/fonts/truetype/noto/NotoSansDevanagari-Regular.ttf", "/usr/share/fonts/truetype/noto/NotoSansDevanagari-Bold.ttf", True),
    ("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", False),
    (r"C:\Windows\Fonts\arial.ttf", r"C:\Windows\Fonts\arialbd.ttf", False),
)


def register_unicode_fonts() -> Tuple[str, str, bool]:
    """Register Unicode TTF fonts (preferring Devanagari-capable fonts for Hindi + English)."""
    global _FONT_REGISTERED, _FONT_REGULAR, _FONT_BOLD, _FONT_HAS_DEVANAGARI
    if _FONT_REGISTERED:
        return _FONT_REGULAR, _FONT_BOLD, _FONT_HAS_DEVANAGARI

    for reg_path, bold_path, is_deva in _UNICODE_FONT_CANDIDATES:
        if os.path.isfile(reg_path):
            try:
                pdfmetrics.registerFont(TTFont("ASUnicode", reg_path))
                if os.path.isfile(bold_path):
                    pdfmetrics.registerFont(TTFont("ASUnicodeBold", bold_path))
                    _FONT_BOLD = "ASUnicodeBold"
                else:
                    _FONT_BOLD = "ASUnicode"
                _FONT_REGULAR = "ASUnicode"
                _FONT_HAS_DEVANAGARI = is_deva
                pdfmetrics.registerFontFamily(
                    "ASUnicode",
                    normal=_FONT_REGULAR,
                    bold=_FONT_BOLD,
                    italic=_FONT_REGULAR,
                    boldItalic=_FONT_BOLD,
                )
                break
            except Exception:
                continue

    _FONT_REGISTERED = True
    return _FONT_REGULAR, _FONT_BOLD, _FONT_HAS_DEVANAGARI


def get_font_names() -> Tuple[str, str, bool]:
    return register_unicode_fonts()


DENSITY_PRESETS: Dict[str, Dict[str, float]] = {
    "ultra": {
        "font_cell": 6.4,
        "leading_cell": 7.8,
        "font_head": 6.5,
        "leading_head": 7.8,
        "pad_v": 1.6,
        "pad_h": 3.0,
        "margin_x_mm": 6.5,
        "header_full_mm": 15.0,
        "header_min_mm": 9.5,
        "header_none_mm": 4.0,
        "footer_mm": 7.0,
        "spacer_mm": 1.8,
    },
    "compact": {
        "font_cell": 7.2,
        "leading_cell": 9.0,
        "font_head": 7.2,
        "leading_head": 9.0,
        "pad_v": 2.4,
        "pad_h": 4.0,
        "margin_x_mm": 8.5,
        "header_full_mm": 16.5,
        "header_min_mm": 10.5,
        "header_none_mm": 5.0,
        "footer_mm": 8.0,
        "spacer_mm": 2.4,
    },
    "standard": {
        "font_cell": 7.8,
        "leading_cell": 10.2,
        "font_head": 7.8,
        "leading_head": 10.0,
        "pad_v": 3.5,
        "pad_h": 4.8,
        "margin_x_mm": 11.0,
        "header_full_mm": 20.0,
        "header_min_mm": 12.0,
        "header_none_mm": 6.0,
        "footer_mm": 9.5,
        "spacer_mm": 3.2,
    },
}


def normalize_density(density: Optional[str]) -> str:
    d = str(density or "compact").strip().lower()
    return d if d in DENSITY_PRESETS else "compact"


def get_pdf_styles(density: str = "compact") -> StyleSheet1:
    d_key = normalize_density(density)
    dp = DENSITY_PRESETS[d_key]
    reg, bold, _ = register_unicode_fonts()
    styles = getSampleStyleSheet()
    fc = dp["font_cell"]
    lc = dp["leading_cell"]
    fh = dp["font_head"]
    lh = dp["leading_head"]
    custom = [
        ParagraphStyle("ASTitle", parent=styles["Title"], fontName=bold, fontSize=13.5 if d_key != "ultra" else 11.5, leading=16 if d_key != "ultra" else 13.5, textColor=PDF_COLORS["primary_dark"], alignment=TA_LEFT, spaceAfter=1),
        ParagraphStyle("ASDocType", parent=styles["Heading2"], fontName=bold, fontSize=9.8 if d_key != "ultra" else 8.4, leading=12 if d_key != "ultra" else 10, textColor=PDF_COLORS["primary_mid"], alignment=TA_LEFT, spaceBefore=2, spaceAfter=2.5),
        ParagraphStyle("ASSection", parent=styles["Heading3"], fontName=bold, fontSize=8.6 if d_key != "ultra" else 7.6, leading=10.5 if d_key != "ultra" else 9.2, textColor=PDF_COLORS["primary_dark"], spaceBefore=4, spaceAfter=1.5),
        ParagraphStyle("ASBody", parent=styles["Normal"], fontName=reg, fontSize=fc + 0.5, leading=lc + 0.8, textColor=PDF_COLORS["text"]),
        ParagraphStyle("ASBodyBold", parent=styles["Normal"], fontName=bold, fontSize=fc + 0.5, leading=lc + 0.8, textColor=PDF_COLORS["text"]),
        ParagraphStyle("ASMuted", parent=styles["Normal"], fontName=reg, fontSize=max(5.8, fc - 0.6), leading=max(7.0, lc - 0.8), textColor=PDF_COLORS["muted"]),
        ParagraphStyle("ASCell", parent=styles["Normal"], fontName=reg, fontSize=fc, leading=lc, textColor=PDF_COLORS["text"]),
        ParagraphStyle("ASCellBold", parent=styles["Normal"], fontName=bold, fontSize=fc, leading=lc, textColor=PDF_COLORS["text"]),
        ParagraphStyle("ASCellHead", parent=styles["Normal"], fontName=bold, fontSize=fh, leading=lh, textColor=PDF_COLORS["white"], alignment=TA_LEFT),
        ParagraphStyle("ASCellHeadRight", parent=styles["Normal"], fontName=bold, fontSize=fh, leading=lh, textColor=PDF_COLORS["white"], alignment=TA_RIGHT),
        ParagraphStyle("ASCellRight", parent=styles["Normal"], fontName=reg, fontSize=fc, leading=lc, textColor=PDF_COLORS["text"], alignment=TA_RIGHT),
        ParagraphStyle("ASCellCenter", parent=styles["Normal"], fontName=reg, fontSize=fc, leading=lc, textColor=PDF_COLORS["text"], alignment=TA_CENTER),
        ParagraphStyle("ASCenter", parent=styles["Normal"], fontName=reg, fontSize=8.5, leading=11.5, textColor=PDF_COLORS["text"], alignment=TA_CENTER),
        ParagraphStyle("ASCenterBold", parent=styles["Normal"], fontName=bold, fontSize=11, leading=14.5, textColor=PDF_COLORS["primary_dark"], alignment=TA_CENTER),
        ParagraphStyle("ASCertName", parent=styles["Normal"], fontName=bold, fontSize=20, leading=25, textColor=PDF_COLORS["primary_dark"], alignment=TA_CENTER),
        ParagraphStyle("ASCardTitle", parent=styles["Normal"], fontName=bold, fontSize=max(6.8, fc + 0.8), leading=max(8.2, lc + 0.8), textColor=PDF_COLORS["white"]),
        ParagraphStyle("ASCardSub", parent=styles["Normal"], fontName=reg, fontSize=max(5.6, fc - 0.8), leading=max(6.8, lc - 1.0), textColor=colors.HexColor("#e0f2fe")),
    ]
    for st in custom:
        if st.name in styles.byName:
            styles.byName[st.name] = st
        else:
            styles.add(st)
    return styles


def safe_pdf_text(val: Any) -> str:
    """Escape XML entities for ReportLab Paragraph while preserving Unicode Devanagari & INR."""
    s = str(val if val is not None else "")
    _, _, has_deva = register_unicode_fonts()
    if not has_deva:
        s = s.replace("₹", "INR ")
    s = (
        s.replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )
    return s


def make_numbered_canvas(
    *,
    footer_left: str,
    margin_x: float,
    footer_h: float,
    page_w: float,
    font_reg: str,
) -> Any:
    """Return a ReportLab Canvas subclass that stamps accurate `Page X of Y` footers."""
    class _NumberedCanvas(rl_canvas.Canvas):
        def __init__(self, *args: Any, **kwargs: Any) -> None:
            super().__init__(*args, **kwargs)
            self._saved_page_states: List[Dict[str, Any]] = []

        def showPage(self) -> None:
            self._saved_page_states.append(dict(self.__dict__))
            self._startPage()

        def save(self) -> None:
            total = len(self._saved_page_states)
            for state in self._saved_page_states:
                self.__dict__.update(state)
                self._draw_page_number(total)
                super().showPage()
            super().save()

        def _draw_page_number(self, total_pages: int) -> None:
            self.saveState()
            self.setStrokeColor(PDF_COLORS["border_subtle"])
            self.setLineWidth(0.45)
            self.line(margin_x, footer_h, page_w - margin_x, footer_h)
            self.setFillColor(PDF_COLORS["muted"])
            self.setFont(font_reg, 6.4)
            self.drawString(margin_x, footer_h - 3.6 * mm, footer_left)
            self.drawRightString(page_w - margin_x, footer_h - 3.6 * mm, f"Page {self._pageNumber} of {total_pages}")
            self.restoreState()

    return _NumberedCanvas


def get_usable_width(is_landscape: bool = False, density: str = "compact") -> float:
    """Return printable frame width in points for the requested orientation and density."""
    d_key = normalize_density(density)
    dp = DENSITY_PRESETS[d_key]
    pw, _ = landscape(A4) if is_landscape else A4
    return pw - 2 * (dp["margin_x_mm"] * mm)


def build_institute_doc_template(
    buf: Any,
    *,
    doc_title: str,
    cfg: Dict[str, Any],
    ref_no: str = "",
    session_label: str = "",
    issue_date: str = "",
    logo_path: Optional[str] = None,
    is_landscape: bool = False,
    office_copy: bool = False,
    watermark: str = "",
    density: str = "compact",
    header_mode: str = "full",
) -> BaseDocTemplate:
    """Create a compact-by-default A4 BaseDocTemplate with branded header, footer, logo & page numbers."""
    d_key = normalize_density(density)
    dp = DENSITY_PRESETS[d_key]
    h_mode = str(header_mode or "full").strip().lower()
    if h_mode not in ("full", "minimal", "none"):
        h_mode = "full"

    pagesize = landscape(A4) if is_landscape else A4
    pw, ph = pagesize
    margin_x = dp["margin_x_mm"] * mm
    header_h = (
        dp["header_none_mm"] if h_mode == "none" else (dp["header_min_mm"] if h_mode == "minimal" else dp["header_full_mm"])
    ) * mm
    footer_h = dp["footer_mm"] * mm
    top_gap = 2.0 * mm if h_mode != "none" else 0.5 * mm
    bot_gap = 1.8 * mm

    frame = Frame(
        margin_x,
        footer_h + bot_gap,
        pw - 2 * margin_x,
        ph - header_h - footer_h - top_gap - bot_gap,
        leftPadding=0,
        rightPadding=0,
        topPadding=0,
        bottomPadding=0,
        id="main",
    )

    reg, bold, _ = register_unicode_fonts()
    inst_name = str(cfg.get("INSTITUTE_FULL_NAME") or cfg.get("INSTITUTE_NAME") or "AS Institute")
    contact_parts = [p for p in [cfg.get("INSTITUTE_ADDRESS"), cfg.get("INSTITUTE_PHONE"), cfg.get("INSTITUTE_EMAIL")] if str(p or "").strip()]
    contact_line = "  |  ".join(str(p).strip() for p in contact_parts)[:140]
    issued = issue_date or datetime.now().strftime("%d/%m/%Y %I:%M %p")
    bar_color = PDF_COLORS["office_navy"] if office_copy else PDF_COLORS["primary_dark"]
    accent_color = PDF_COLORS["office_gold"] if office_copy else PDF_COLORS["primary_soft"]

    def _draw_chrome(canvas: Any, doc: Any) -> None:
        canvas.saveState()
        if watermark:
            canvas.saveState()
            canvas.setFont(bold, 40)
            canvas.setFillColor(colors.Color(0.85, 0.90, 0.95, alpha=0.32))
            canvas.translate(pw / 2, ph / 2)
            canvas.rotate(32)
            canvas.drawCentredString(0, 0, watermark[:28])
            canvas.restoreState()

        right_x = pw - margin_x
        if h_mode == "full":
            canvas.setFillColor(bar_color)
            canvas.rect(0, ph - header_h, pw, header_h, stroke=0, fill=1)
            canvas.setFillColor(accent_color)
            canvas.rect(0, ph - header_h - 1.0 * mm, pw, 1.0 * mm, stroke=0, fill=1)

            text_x = margin_x
            logo_sz = max(9.5 * mm, header_h - 4.0 * mm)
            if logo_path and os.path.isfile(logo_path):
                try:
                    canvas.setFillColor(colors.white)
                    canvas.roundRect(margin_x, ph - header_h + 2.0 * mm, logo_sz, logo_sz, 1.5 * mm, stroke=0, fill=1)
                    canvas.drawImage(logo_path, margin_x + 0.6 * mm, ph - header_h + 2.6 * mm, width=logo_sz - 1.2 * mm, height=logo_sz - 1.2 * mm, preserveAspectRatio=True, mask="auto")
                    text_x = margin_x + logo_sz + 3.0 * mm
                except Exception:
                    pass

            canvas.setFillColor(colors.white)
            canvas.setFont(bold, 11.2 if d_key != "ultra" else 9.8)
            canvas.drawString(text_x, ph - header_h * 0.36, inst_name[:72])
            canvas.setFont(reg, 6.4 if d_key != "ultra" else 5.8)
            canvas.setFillColor(colors.HexColor("#e0f2fe"))
            canvas.drawString(text_x, ph - header_h * 0.63, contact_line or "Coaching Management Portal • Official Document")
            canvas.setFont(bold, 7.6 if d_key != "ultra" else 6.8)
            canvas.setFillColor(accent_color if office_copy else colors.white)
            canvas.drawString(text_x, ph - header_h * 0.87, doc_title[:85])

            canvas.setFont(bold, 6.6)
            canvas.setFillColor(colors.white)
            if ref_no:
                canvas.drawRightString(right_x, ph - header_h * 0.36, f"Ref: {ref_no}")
            canvas.setFont(reg, 6.2)
            canvas.setFillColor(colors.HexColor("#e0f2fe"))
            if session_label:
                canvas.drawRightString(right_x, ph - header_h * 0.63, f"Session: {session_label}")
            canvas.drawRightString(right_x, ph - header_h * 0.87, f"Issued: {issued}")
        elif h_mode == "minimal":
            canvas.setFillColor(bar_color)
            canvas.rect(0, ph - header_h, pw, header_h, stroke=0, fill=1)
            canvas.setFillColor(colors.white)
            canvas.setFont(bold, 8.2)
            canvas.drawString(margin_x, ph - header_h * 0.66, f"{inst_name[:42]}  —  {doc_title[:56]}")
            canvas.setFont(reg, 6.4)
            canvas.setFillColor(colors.HexColor("#e0f2fe"))
            meta_r = "  |  ".join(x for x in (f"Ref: {ref_no}" if ref_no else "", f"Session: {session_label}" if session_label else "", issued) if x)
            canvas.drawRightString(right_x, ph - header_h * 0.66, meta_r)

        canvas.restoreState()

    doc = BaseDocTemplate(
        buf,
        pagesize=pagesize,
        leftMargin=margin_x,
        rightMargin=margin_x,
        topMargin=header_h + top_gap,
        bottomMargin=footer_h + bot_gap,
        title=doc_title,
        author=inst_name,
    )
    doc._as_numbered_canvas_factory = make_numbered_canvas(  # type: ignore[attr-defined]
        footer_left=f"{inst_name[:52]}  |  Computer-generated document",
        margin_x=margin_x,
        footer_h=footer_h,
        page_w=pw,
        font_reg=reg,
    )
    doc.addPageTemplates([PageTemplate(id="branded", frames=[frame], onPage=_draw_chrome)])
    return doc
