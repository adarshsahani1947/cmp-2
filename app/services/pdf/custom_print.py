"""
Coaching Management Portal — Customizable Compact Print Builder
(`app/services/pdf/custom_print.py`)

Allows Administrators to print exactly the fields/sections they want for:
  - A single Student or a group/filter of Students
  - A single Teacher or a group/filter of Teachers

Layouts:
  - `table`   : Ultra-dense repeating-header roster/directory table (30–55+ rows/page)
  - `cards`   : Multi-up compact profile cards (2-col portrait / 3-col landscape, 4–9 cards/page)
  - `dossier` : Compact 4-column key-value sheet packing full profile + summaries tightly

Privacy:
  - Female students' phone, emergency phone, and email are always masked via
    `safe_student_contact()`.
  - Aadhaar / `national_id` is always masked to `**** **** XXXX` in bulk/custom prints.
"""

from __future__ import annotations

import os
from typing import Any, Dict, List, Optional, Sequence, Tuple

from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.platypus import (
    Image as RLImage,
    KeepTogether,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

from app.config.settings import LEGACY_PHOTOS_DIR, PHOTOS_DIR
from app.services.domain import mask_aadhaar_value, safe_student_contact
from app.services.i18n import format_indian_date, format_inr
from app.services.pdf.documents import _data_table, _render_pdf
from app.services.pdf.styles import (
    DENSITY_PRESETS,
    PDF_COLORS,
    get_pdf_styles,
    get_usable_width,
    normalize_density,
    safe_pdf_text,
)

# Field tuples: (key, label, short_label, category, weight, default_selected, align)
STUDENT_PRINT_FIELDS: List[Dict[str, Any]] = [
    {"key": "admission_number", "label": "Admission Number", "short": "Adm No", "category": "Identity", "weight": 1.15, "default": True, "align": "left"},
    {"key": "roll_number", "label": "Roll Number", "short": "Roll", "category": "Identity", "weight": 0.72, "default": True, "align": "center"},
    {"key": "name", "label": "Student Full Name", "short": "Student Name", "category": "Identity", "weight": 2.25, "default": True, "align": "left"},
    {"key": "gender", "label": "Gender", "short": "Gen", "category": "Identity", "weight": 0.75, "default": True, "align": "center"},
    {"key": "dob", "label": "Date of Birth", "short": "DOB", "category": "Identity", "weight": 1.15, "default": False, "align": "center"},
    {"key": "school_class", "label": "Class / Course", "short": "Class", "category": "Academic", "weight": 1.15, "default": True, "align": "left"},
    {"key": "batch", "label": "Batch / Group", "short": "Batch", "category": "Academic", "weight": 1.0, "default": True, "align": "left"},
    {"key": "stream", "label": "Stream", "short": "Stream", "category": "Academic", "weight": 0.95, "default": False, "align": "left"},
    {"key": "academic_session", "label": "Academic Session", "short": "Session", "category": "Academic", "weight": 1.0, "default": False, "align": "center"},
    {"key": "admission_date", "label": "Admission Date", "short": "Adm Date", "category": "Academic", "weight": 1.1, "default": False, "align": "center"},
    {"key": "status", "label": "Status", "short": "Status", "category": "Identity", "weight": 0.85, "default": True, "align": "center"},
    {"key": "father_name", "label": "Father's Name", "short": "Father Name", "category": "Family & Contact", "weight": 1.9, "default": True, "align": "left"},
    {"key": "mother_name", "label": "Mother's Name", "short": "Mother Name", "category": "Family & Contact", "weight": 1.8, "default": False, "align": "left"},
    {"key": "phone", "label": "Mobile (Female Masked)", "short": "Mobile", "category": "Family & Contact", "weight": 1.35, "default": True, "align": "center"},
    {"key": "emergency_phone", "label": "Emergency Phone (Female Masked)", "short": "Emrg Phone", "category": "Family & Contact", "weight": 1.35, "default": False, "align": "center"},
    {"key": "email", "label": "Email (Female Masked)", "short": "Email", "category": "Family & Contact", "weight": 1.85, "default": False, "align": "left"},
    {"key": "national_id", "label": "Aadhaar / ID (Always Masked)", "short": "ID (Masked)", "category": "Family & Contact", "weight": 1.45, "default": False, "align": "center"},
    {"key": "address", "label": "Postal Address (Combined)", "short": "Address", "category": "Address", "weight": 2.6, "default": True, "align": "left"},
    {"key": "monthly_fee", "label": "Monthly Tuition Fee", "short": "Fee/Mo", "category": "Fees & Transport", "weight": 1.05, "default": False, "align": "right"},
    {"key": "bus_info", "label": "Bus Route / Stop / Fee", "short": "Transport", "category": "Fees & Transport", "weight": 1.65, "default": False, "align": "left"},
    {"key": "att_summary", "label": "Attendance Summary (P/A/L %)", "short": "Attendance", "category": "Live Summaries", "weight": 1.45, "default": False, "align": "center"},
    {"key": "fee_summary", "label": "Fee Paid Summary", "short": "Fee Paid", "category": "Live Summaries", "weight": 1.35, "default": False, "align": "right"},
    {"key": "signature_col", "label": "Blank Signature Column", "short": "Signature", "category": "Sheet Extras", "weight": 1.35, "default": False, "align": "center"},
]

TEACHER_PRINT_FIELDS: List[Dict[str, Any]] = [
    {"key": "full_name", "label": "Faculty Full Name", "short": "Faculty Name", "category": "Identity", "weight": 2.2, "default": True, "align": "left"},
    {"key": "username", "label": "Username", "short": "Username", "category": "Identity", "weight": 1.15, "default": False, "align": "left"},
    {"key": "status", "label": "Status", "short": "Status", "category": "Identity", "weight": 0.85, "default": True, "align": "center"},
    {"key": "joining_date", "label": "Joining Date", "short": "Joined", "category": "Identity", "weight": 1.1, "default": True, "align": "center"},
    {"key": "subject", "label": "Primary Subject", "short": "Subject", "category": "Academic", "weight": 1.4, "default": True, "align": "left"},
    {"key": "qualification", "label": "Qualification", "short": "Qual.", "category": "Academic", "weight": 1.35, "default": True, "align": "left"},
    {"key": "class_assignments", "label": "Assigned Classes / Batches", "short": "Class Teacher Of", "category": "Academic", "weight": 1.95, "default": True, "align": "left"},
    {"key": "phone", "label": "Mobile Number", "short": "Mobile", "category": "Contact", "weight": 1.3, "default": True, "align": "center"},
    {"key": "email", "label": "Email Address", "short": "Email", "category": "Contact", "weight": 1.85, "default": False, "align": "left"},
    {"key": "national_id", "label": "Aadhaar / ID (Always Masked)", "short": "ID (Masked)", "category": "Contact", "weight": 1.45, "default": False, "align": "center"},
    {"key": "address", "label": "Postal Address (Combined)", "short": "Address", "category": "Contact", "weight": 2.4, "default": False, "align": "left"},
    {"key": "salary_amount", "label": "Monthly Salary", "short": "Salary", "category": "Compensation & Access", "weight": 1.15, "default": False, "align": "right"},
    {"key": "permissions", "label": "Granted Permissions", "short": "Permissions", "category": "Compensation & Access", "weight": 2.2, "default": False, "align": "left"},
    {"key": "att_summary", "label": "Attendance Summary (P/A/L %)", "short": "Attendance", "category": "Live Summaries", "weight": 1.45, "default": False, "align": "center"},
    {"key": "payout_summary", "label": "Payouts Recorded Summary", "short": "Payouts", "category": "Live Summaries", "weight": 1.35, "default": False, "align": "right"},
    {"key": "signature_col", "label": "Blank Signature Column", "short": "Signature", "category": "Sheet Extras", "weight": 1.35, "default": False, "align": "center"},
]

STUDENT_FIELD_MAP: Dict[str, Dict[str, Any]] = {f["key"]: f for f in STUDENT_PRINT_FIELDS}
TEACHER_FIELD_MAP: Dict[str, Dict[str, Any]] = {f["key"]: f for f in TEACHER_PRINT_FIELDS}

_PERM_SHORT = (
    ("can_add_student", "Enroll"),
    ("can_edit_student", "EditStu"),
    ("can_approve_admissions", "Approve"),
    ("can_update_fees", "Fees"),
    ("can_manage_exams", "Exams"),
    ("can_post_notices", "Notices"),
)


def get_print_fields(entity_type: str) -> List[Dict[str, Any]]:
    return TEACHER_PRINT_FIELDS if str(entity_type).lower() == "teacher" else STUDENT_PRINT_FIELDS


def resolve_selected_fields(entity_type: str, requested_keys: Optional[Sequence[str]]) -> List[Dict[str, Any]]:
    catalog = get_print_fields(entity_type)
    fmap = {f["key"]: f for f in catalog}
    chosen: List[Dict[str, Any]] = []
    seen = set()
    for raw in (requested_keys or ()):
        k = str(raw or "").strip()
        if k in fmap and k not in seen:
            chosen.append(fmap[k])
            seen.add(k)
    if not chosen:
        chosen = [f for f in catalog if f.get("default")]
    return chosen


def _combine_address(rec: Dict[str, Any]) -> str:
    parts = [
        str(rec.get("address_line") or "").strip(),
        str(rec.get("post_office") or "").strip(),
        str(rec.get("city_block") or "").strip(),
        str(rec.get("district") or "").strip(),
        str(rec.get("state") or "").strip(),
        str(rec.get("postal_code") or "").strip(),
    ]
    return ", ".join(p for p in parts if p) or "-"


def _resolve_photo_path(fname: str) -> Optional[str]:
    clean = os.path.basename(str(fname or "").strip())
    if not clean:
        return None
    for base_dir in (PHOTOS_DIR, LEGACY_PHOTOS_DIR):
        real_base = os.path.realpath(base_dir)
        cand = os.path.realpath(os.path.join(base_dir, clean))
        if (cand == real_base or cand.startswith(real_base + os.sep)) and os.path.isfile(cand):
            return cand
    return None


def _safe_decrypt_last4(raw_val: Any) -> str:
    s = str(raw_val or "").strip()
    if not s:
        return ""
    if s.startswith("enc:"):
        try:
            from app.core.crypto import decrypt_sensitive
            s = decrypt_sensitive(s)
        except Exception:
            return ""
    return mask_aadhaar_value(s)


def format_person_field(entity_type: str, rec: Dict[str, Any], key: str) -> str:
    """Return a clean, privacy-safe display string for one field of a student or teacher."""
    if key == "signature_col":
        return ""

    if str(entity_type).lower() == "student":
        if key == "phone":
            return safe_student_contact(rec, "phone", is_self=False) or "-"
        if key == "emergency_phone":
            return safe_student_contact(rec, "emergency_phone", is_self=False) or "-"
        if key == "email":
            return safe_student_contact(rec, "email", is_self=False) or "-"
        if key == "national_id":
            masked = str(rec.get("national_id_masked") or "").strip()
            return masked or _safe_decrypt_last4(rec.get("national_id")) or "-"
        if key == "dob":
            return format_indian_date(rec.get("dob")) if rec.get("dob") else "-"
        if key == "admission_date":
            return format_indian_date(rec.get("admission_date")) if rec.get("admission_date") else "-"
        if key == "address":
            return _combine_address(rec)
        if key == "monthly_fee":
            return format_inr(rec.get("monthly_fee") or 0)
        if key == "bus_info":
            r_name = str(rec.get("bus_route_name") or "").strip()
            b_stop = str(rec.get("bus_stop") or "").strip()
            b_fee = float(rec.get("bus_monthly_fee") or 0.0)
            parts = [p for p in (r_name, b_stop, (format_inr(b_fee) + "/mo") if b_fee > 0 else "") if p]
            return " | ".join(parts) or "-"
        if key == "att_summary":
            att = rec.get("_att_summary") or {}
            tot = int(att.get("total") or 0)
            if not tot:
                return "0 recs"
            p = int(att.get("present") or 0)
            a = int(att.get("absent") or 0)
            lv = int(att.get("leave") or 0)
            pct = round((p / tot) * 100.0, 1)
            return f"P:{p} A:{a} L:{lv} ({pct:g}%)"
        if key == "fee_summary":
            fs = rec.get("_fee_summary") or {}
            cnt = int(fs.get("count") or 0)
            amt = float(fs.get("total_paid") or 0.0)
            return f"{format_inr(amt)} ({cnt})" if cnt else "₹0 (0)"
        return str(rec.get(key) or "").strip() or "-"

    # Teacher
    if key == "national_id":
        return _safe_decrypt_last4(rec.get("national_id")) or "-"
    if key == "joining_date":
        return format_indian_date(rec.get("joining_date")) if rec.get("joining_date") else "-"
    if key == "address":
        return _combine_address(rec)
    if key == "salary_amount":
        return format_inr(rec.get("salary_amount") or 0)
    if key == "class_assignments":
        assigns = rec.get("_class_assignments") or []
        return ", ".join(assigns) if assigns else "-"
    if key == "permissions":
        perms = [lbl for pkey, lbl in _PERM_SHORT if int(rec.get(pkey) or 0) == 1]
        return ", ".join(perms) if perms else "None"
    if key == "att_summary":
        att = rec.get("_att_summary") or {}
        tot = int(att.get("total") or 0)
        if not tot:
            return "0 recs"
        p = int(att.get("present") or 0)
        a = int(att.get("absent") or 0)
        lv = int(att.get("leave") or 0)
        pct = round((p / tot) * 100.0, 1)
        return f"P:{p} A:{a} L:{lv} ({pct:g}%)"
    if key == "payout_summary":
        ps = rec.get("_payout_summary") or {}
        cnt = int(ps.get("count") or 0)
        amt = float(ps.get("total_paid") or 0.0)
        return f"{format_inr(amt)} ({cnt})" if cnt else "₹0 (0)"
    return str(rec.get(key) or "").strip() or "-"


def _build_cards_flowables(
    entity_type: str,
    records: Sequence[Dict[str, Any]],
    fields: Sequence[Dict[str, Any]],
    *,
    is_landscape: bool,
    density: str,
    include_photo: bool,
    compact_empty: bool,
) -> List[Any]:
    d_key = normalize_density(density)
    dp = DENSITY_PRESETS[d_key]
    st = get_pdf_styles(d_key)
    uw = get_usable_width(is_landscape=is_landscape, density=d_key)

    cols = 3 if is_landscape else (2 if d_key != "standard" else 2)
    gutter = 3.2 * mm if d_key != "ultra" else 2.2 * mm
    card_w = (uw - gutter * (cols - 1)) / cols
    is_stu = str(entity_type).lower() == "student"

    def _make_card(rec: Dict[str, Any]) -> Any:
        title_txt = str(rec.get("name") if is_stu else rec.get("full_name") or "-")
        sub_parts = (
            [f"Adm: {rec.get('admission_number') or '-'}", f"Roll: {rec.get('roll_number') or '-'}", str(rec.get("school_class") or "")]
            if is_stu
            else [str(rec.get("subject") or "Faculty"), str(rec.get("status") or "Active")]
        )
        sub_txt = "  |  ".join(p for p in sub_parts if p)

        # Build header strip (with optional compact photo)
        hdr_cells: List[Any] = [
            Paragraph(f"<b>{safe_pdf_text(title_txt[:42])}</b><br/><font size='{max(5.2, dp['font_cell'] - 1.0)}'>{safe_pdf_text(sub_txt[:56])}</font>", st["ASCardTitle"])
        ]
        hdr_widths: List[float] = [card_w]
        if include_photo:
            pp = _resolve_photo_path(str(rec.get("photo") or ""))
            if pp:
                try:
                    thumb_sz = 10.5 * mm if d_key == "ultra" else 12.5 * mm
                    img = RLImage(pp, width=thumb_sz, height=thumb_sz, kind="proportional")
                    hdr_cells = [img, hdr_cells[0]]
                    hdr_widths = [thumb_sz + 2 * mm, card_w - thumb_sz - 2 * mm]
                except Exception:
                    pass

        card_rows: List[List[Any]] = [hdr_cells]
        row_styles: List[Tuple[Any, ...]] = [
            ("BACKGROUND", (0, 0), (-1, 0), PDF_COLORS["primary_dark"]),
            ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, 0), dp["pad_v"] + 0.6),
            ("BOTTOMPADDING", (0, 0), (-1, 0), dp["pad_v"] + 0.6),
            ("LEFTPADDING", (0, 0), (-1, 0), dp["pad_h"]),
            ("RIGHTPADDING", (0, 0), (-1, 0), dp["pad_h"]),
        ]
        if len(hdr_cells) == 2:
            row_styles.append(("SPAN", (0, 0), (0, 0)))

        body_rows: List[List[Any]] = []
        skip_title_keys = {"name"} if is_stu else {"full_name"}
        for f in fields:
            fk = f["key"]
            if fk in skip_title_keys:
                continue
            val = format_person_field(entity_type, rec, fk)
            if compact_empty and val in ("-", "") and fk != "signature_col":
                continue
            if fk == "signature_col":
                val = "________________"
            body_rows.append([
                Paragraph(safe_pdf_text(f["short"]), st["ASCellBold"]),
                Paragraph(safe_pdf_text(val), st["ASCell"]),
            ])

        inner_body = Table(body_rows or [[Paragraph("-", st["ASMuted"]), Paragraph("-", st["ASMuted"])]], colWidths=[card_w * 0.34, card_w * 0.66])
        inner_body.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), PDF_COLORS["bg_tint"]),
            ("LINEBELOW", (0, 0), (-1, -2), 0.25, PDF_COLORS["border_subtle"]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), max(1.0, dp["pad_v"] - 0.5)),
            ("BOTTOMPADDING", (0, 0), (-1, -1), max(1.0, dp["pad_v"] - 0.5)),
            ("LEFTPADDING", (0, 0), (-1, -1), dp["pad_h"] - 0.6),
            ("RIGHTPADDING", (0, 0), (-1, -1), dp["pad_h"] - 0.6),
        ]))

        hdr_tbl = Table(card_rows, colWidths=hdr_widths)
        hdr_tbl.setStyle(TableStyle(row_styles))

        wrapper = Table([[hdr_tbl], [inner_body]], colWidths=[card_w])
        wrapper.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.6, PDF_COLORS["primary_mid"]),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        return wrapper

    story: List[Any] = []
    if not records:
        story.append(Paragraph("No records matched the selected criteria.", st["ASMuted"]))
        return story

    col_widths_grid: List[float] = []
    for c_idx in range(cols):
        col_widths_grid.append(card_w)
        if c_idx < cols - 1:
            col_widths_grid.append(gutter)

    for i in range(0, len(records), cols):
        chunk = records[i : i + cols]
        row_cells: List[Any] = []
        for c_idx in range(cols):
            row_cells.append(_make_card(chunk[c_idx]) if c_idx < len(chunk) else "")
            if c_idx < cols - 1:
                row_cells.append("")
        grid = Table([row_cells], colWidths=col_widths_grid, hAlign="LEFT")
        grid.setStyle(TableStyle([
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(KeepTogether([grid, Spacer(1, gutter)]))
    return story


def _build_dossier_flowables(
    entity_type: str,
    records: Sequence[Dict[str, Any]],
    fields: Sequence[Dict[str, Any]],
    *,
    is_landscape: bool,
    density: str,
    include_photo: bool,
    compact_empty: bool,
) -> List[Any]:
    """Pack compact 4-column key-value dossier blocks so 2–3 full profiles fit on one A4 page."""
    d_key = normalize_density(density)
    dp = DENSITY_PRESETS[d_key]
    st = get_pdf_styles(d_key)
    uw = get_usable_width(is_landscape=is_landscape, density=d_key)
    is_stu = str(entity_type).lower() == "student"

    story: List[Any] = []
    if not records:
        story.append(Paragraph("No records matched the selected criteria.", st["ASMuted"]))
        return story

    for rec in records:
        title_txt = str(rec.get("name") if is_stu else rec.get("full_name") or "-")
        meta_parts = (
            [f"Adm: {rec.get('admission_number') or '-'}", f"Roll: {rec.get('roll_number') or '-'}", str(rec.get("school_class") or ""), str(rec.get("batch") or ""), str(rec.get("status") or "Active")]
            if is_stu
            else [str(rec.get("subject") or "Faculty"), str(rec.get("qualification") or ""), str(rec.get("status") or "Active")]
        )
        meta_txt = "  |  ".join(p for p in meta_parts if p)

        hdr_cells: List[Any] = [Paragraph(f"<b>{safe_pdf_text(title_txt)}</b> &nbsp; <font size='{max(5.8, dp['font_cell'] - 0.5)}'>{safe_pdf_text(meta_txt)}</font>", st["ASCardTitle"])]
        hdr_widths = [uw]
        if include_photo:
            pp = _resolve_photo_path(str(rec.get("photo") or ""))
            if pp:
                try:
                    t_sz = 12 * mm if d_key != "ultra" else 9.5 * mm
                    hdr_cells = [RLImage(pp, width=t_sz, height=t_sz, kind="proportional"), hdr_cells[0]]
                    hdr_widths = [t_sz + 2.5 * mm, uw - t_sz - 2.5 * mm]
                except Exception:
                    pass
        hdr_tbl = Table([hdr_cells], colWidths=hdr_widths)
        hdr_tbl.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), PDF_COLORS["primary_dark"]),
            ("VALIGN", (0, 0), (-1, 0), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, 0), dp["pad_v"] + 0.5),
            ("BOTTOMPADDING", (0, 0), (-1, 0), dp["pad_v"] + 0.5),
            ("LEFTPADDING", (0, 0), (-1, 0), dp["pad_h"]),
            ("RIGHTPADDING", (0, 0), (-1, 0), dp["pad_h"]),
        ]))

        pairs: List[Tuple[str, str]] = []
        for f in fields:
            val = format_person_field(entity_type, rec, f["key"])
            if compact_empty and val in ("-", "") and f["key"] != "signature_col":
                continue
            if f["key"] == "signature_col":
                val = "______________________"
            pairs.append((f["short"], val))

        kv_rows: List[List[Any]] = []
        for i in range(0, len(pairs), 2):
            k1, v1 = pairs[i]
            if i + 1 < len(pairs):
                k2, v2 = pairs[i + 1]
                kv_rows.append([
                    Paragraph(safe_pdf_text(k1), st["ASCellBold"]),
                    Paragraph(safe_pdf_text(v1), st["ASCell"]),
                    Paragraph(safe_pdf_text(k2), st["ASCellBold"]),
                    Paragraph(safe_pdf_text(v2), st["ASCell"]),
                ])
            else:
                kv_rows.append([
                    Paragraph(safe_pdf_text(k1), st["ASCellBold"]),
                    Paragraph(safe_pdf_text(v1), st["ASCell"]),
                    "",
                    "",
                ])

        body_tbl = Table(kv_rows or [[Paragraph("-", st["ASMuted"]), "", "", ""]], colWidths=[uw * 0.16, uw * 0.34, uw * 0.16, uw * 0.34])
        b_style: List[Tuple[Any, ...]] = [
            ("BACKGROUND", (0, 0), (0, -1), PDF_COLORS["bg_tint"]),
            ("BACKGROUND", (2, 0), (2, -1), PDF_COLORS["bg_tint"]),
            ("GRID", (0, 0), (-1, -1), 0.28, PDF_COLORS["border_subtle"]),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("TOPPADDING", (0, 0), (-1, -1), max(1.2, dp["pad_v"] - 0.3)),
            ("BOTTOMPADDING", (0, 0), (-1, -1), max(1.2, dp["pad_v"] - 0.3)),
            ("LEFTPADDING", (0, 0), (-1, -1), dp["pad_h"]),
            ("RIGHTPADDING", (0, 0), (-1, -1), dp["pad_h"]),
        ]
        if len(pairs) % 2 == 1 and kv_rows:
            b_style.append(("SPAN", (1, len(kv_rows) - 1), (3, len(kv_rows) - 1)))
        body_tbl.setStyle(TableStyle(b_style))

        block = Table([[hdr_tbl], [body_tbl]], colWidths=[uw], hAlign="LEFT")
        block.setStyle(TableStyle([
            ("BOX", (0, 0), (-1, -1), 0.6, PDF_COLORS["primary_mid"]),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
            ("TOPPADDING", (0, 0), (-1, -1), 0),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 0),
        ]))
        story.append(KeepTogether([block, Spacer(1, dp["spacer_mm"] * mm + 1.2 * mm)]))
    return story


def build_custom_people_pdf(
    *,
    entity_type: str,
    records: Sequence[Dict[str, Any]],
    selected_fields: Optional[Sequence[str]] = None,
    layout: str = "table",
    density: str = "compact",
    orientation: str = "auto",
    header_mode: str = "full",
    include_photo: bool = False,
    show_serial: bool = True,
    compact_empty: bool = True,
    title: str = "",
    subtitle: str = "",
    cfg: Dict[str, Any],
    base_dir: Optional[str] = None,
) -> bytes:
    """Build a compact customizable PDF for a single student/teacher or a group."""
    ent = "teacher" if str(entity_type).lower() == "teacher" else "student"
    fields = resolve_selected_fields(ent, selected_fields)
    d_key = normalize_density(density)
    dp = DENSITY_PRESETS[d_key]
    st = get_pdf_styles(d_key)

    lay = str(layout or "table").strip().lower()
    if lay not in ("table", "cards", "dossier"):
        lay = "table"

    ori = str(orientation or "auto").strip().lower()
    if ori == "landscape":
        is_landscape = True
    elif ori == "portrait":
        is_landscape = False
    else:
        is_landscape = (lay == "table" and len(fields) >= 7)

    h_mode = str(header_mode or "full").strip().lower()
    if h_mode not in ("full", "minimal", "none"):
        h_mode = "full"

    default_title = ("Faculty Report" if ent == "teacher" else "Student Report") + f" ({len(records)})"
    doc_title = (title or default_title).strip()[:90]
    story: List[Any] = []
    if subtitle and h_mode != "none":
        story.append(Paragraph(safe_pdf_text(subtitle), st["ASMuted"]))
        story.append(Spacer(1, 1.2 * mm))

    if lay == "cards":
        story.extend(
            _build_cards_flowables(
                ent, records, fields,
                is_landscape=is_landscape, density=d_key,
                include_photo=include_photo, compact_empty=compact_empty,
            )
        )
    elif lay == "dossier":
        story.extend(
            _build_dossier_flowables(
                ent, records, fields,
                is_landscape=is_landscape, density=d_key,
                include_photo=include_photo, compact_empty=compact_empty,
            )
        )
    else:
        headers: List[str] = []
        weights: List[float] = []
        right_cols: List[int] = []
        center_cols: List[int] = []
        if show_serial:
            headers.append("#")
            weights.append(0.45)
            center_cols.append(0)
        offset = 1 if show_serial else 0
        for idx, f in enumerate(fields):
            headers.append(f["short"])
            weights.append(float(f["weight"]))
            if f.get("align") == "right":
                right_cols.append(idx + offset)
            elif f.get("align") == "center":
                center_cols.append(idx + offset)

        rows: List[List[str]] = []
        for r_idx, rec in enumerate(records, start=1):
            row: List[str] = [str(r_idx)] if show_serial else []
            for f in fields:
                row.append(format_person_field(ent, rec, f["key"]))
            rows.append(row)

        has_sig = any(f["key"] == "signature_col" for f in fields)
        story.append(
            _data_table(
                headers,
                rows,
                col_widths=weights,
                right_align_cols=right_cols,
                center_align_cols=center_cols,
                density=d_key,
                is_landscape=is_landscape,
                min_row_height=(5.8 * mm if has_sig else 0.0),
            )
        )
        if not rows:
            story.append(Spacer(1, dp["spacer_mm"] * mm))

    return _render_pdf(
        story,
        doc_title=doc_title,
        cfg=cfg,
        ref_no=f"CUSTOM-{'TCH' if ent == 'teacher' else 'STU'}-{len(records)}",
        session_label=str(cfg.get("DEFAULT_ACADEMIC_SESSION") or ""),
        is_landscape=is_landscape,
        base_dir=base_dir,
        density=d_key,
        header_mode=h_mode,
    )
