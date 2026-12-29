"""Tests for compact PDF layout system and Admin Custom Print Studio (Students & Teachers)."""

from __future__ import annotations

import io
from pathlib import Path

from pypdf import PdfReader

from app.core.security import hash_password
from app.database.schema import get_db_connection
from app.factory import create_app
from app.services.pdf import (
    build_admission_form_pdf,
    build_custom_people_pdf,
)
from app.services.pdf.styles import DENSITY_PRESETS


def _setup_app_and_data(tmp_path: Path, monkeypatch):
    main_db = tmp_path / "main.sqlite3"
    exam_db = tmp_path / "exams.sqlite3"
    monkeypatch.setenv("AS_ENV", "testing")
    monkeypatch.setenv("AS_DB_PATH", str(main_db))
    monkeypatch.setenv("EXAM_DB_PATH", str(exam_db))
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-secret-print-studio-1234567890")
    monkeypatch.setenv("MASTER_KEY", "test-master-print-studio-1234567890")
    app = create_app({"TESTING": True, "WTF_CSRF_DISABLED": True})

    with app.app_context():
        conn = get_db_connection(str(main_db))
        try:
            cur = conn.execute(
                "INSERT INTO admins (username, password_hash, full_name, created_at) VALUES (?, ?, ?, ?)",
                ("print_admin", hash_password("PrintAdmin#2026"), "Test Admin", "2026-12-29 00:00:00"),
            )
            admin_id = int(cur.lastrowid)

            # Seed students (one female with private contact & Aadhaar, one male)
            s_cur1 = conn.execute(
                """
                INSERT INTO students (
                    admission_number, username, password_hash, name, father_name,
                    gender, school_class, batch, roll_number, phone, email, national_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "00901", "priya_stu", hash_password("Pass@123"), "Priya Sharma", "Rajesh Sharma",
                    "Female", "Class 10", "Morning", "1", "9876543210", "priya@secret.example", "123456789012", "Active",
                ),
            )
            s1_id = int(s_cur1.lastrowid)

            s_cur2 = conn.execute(
                """
                INSERT INTO students (
                    admission_number, username, password_hash, name, father_name,
                    gender, school_class, batch, roll_number, phone, email, national_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "00902", "arjun_stu", hash_password("Pass@123"), "Arjun Verma", "Suresh Verma",
                    "Male", "Class 10", "Morning", "2", "9123456789", "arjun@example.com", "987654321098", "Active",
                ),
            )
            s2_id = int(s_cur2.lastrowid)

            # Seed teachers
            t_cur1 = conn.execute(
                """
                INSERT INTO teachers (
                    username, password_hash, full_name, subject, qualification,
                    phone, email, national_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "phy_teacher", hash_password("Teach@123"), "Dr. Meera Iyer", "Physics", "Ph.D",
                    "9988776655", "meera@school.example", "234567890123", "Active",
                ),
            )
            t1_id = int(t_cur1.lastrowid)

            t_cur2 = conn.execute(
                """
                INSERT INTO teachers (
                    username, password_hash, full_name, subject, qualification,
                    phone, email, national_id, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    "math_teacher", hash_password("Teach@123"), "Prof. Kabir Rao", "Mathematics", "M.Sc",
                    "9900112233", "kabir@school.example", "345678901234", "Active",
                ),
            )
            t2_id = int(t_cur2.lastrowid)

            conn.execute(
                "INSERT INTO class_teacher_assignments (teacher_id, school_class, batch) VALUES (?, ?, ?)",
                (t1_id, "Class 10", "Morning"),
            )
            conn.commit()
        finally:
            conn.close()

    return app, {
        "admin_id": admin_id,
        "s1_id": s1_id,
        "s2_id": s2_id,
        "t1_id": t1_id,
        "t2_id": t2_id,
    }


def _extract_pdf_text(pdf_bytes: bytes) -> tuple[int, str]:
    reader = PdfReader(io.BytesIO(pdf_bytes))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
    return len(reader.pages), text


def _cfg():
    return {
        "INSTITUTE_NAME": "Apex Academy",
        "INSTITUTE_FULL_NAME": "Apex Coaching Academy",
        "INSTITUTE_TAGLINE": "Excellence in Learning",
        "INSTITUTE_ADDRESS": "Patna, Bihar",
        "CLASS_LABEL": "Class",
        "GROUP_LABEL": "Batch",
    }


def test_compact_density_presets_exist():
    assert set(DENSITY_PRESETS.keys()) >= {"ultra", "compact", "standard"}
    assert DENSITY_PRESETS["ultra"]["margin_x_mm"] < DENSITY_PRESETS["compact"]["margin_x_mm"]
    assert DENSITY_PRESETS["compact"]["margin_x_mm"] < DENSITY_PRESETS["standard"]["margin_x_mm"]


def test_custom_people_pdf_layouts_and_privacy_masking():
    students = [
        {
            "id": 1,
            "admission_number": "A-001",
            "roll_number": "1",
            "name": "Priya Kumari",
            "father_name": "Ramesh Kumar",
            "gender": "Female",
            "school_class": "Class 10",
            "batch": "Morning",
            "phone": "9876543210",
            "email": "priya.private@example.com",
            "national_id": "123456789012",
            "status": "Active",
        },
        {
            "id": 2,
            "admission_number": "A-002",
            "roll_number": "2",
            "name": "Rohan Das",
            "father_name": "Mohan Das",
            "gender": "Male",
            "school_class": "Class 10",
            "batch": "Morning",
            "phone": "9111222333",
            "email": "rohan@example.com",
            "national_id": "998877665544",
            "status": "Active",
        },
    ]

    for layout in ("table", "cards", "dossier"):
        for header_mode in ("full", "minimal", "none"):
            pdf_bytes = build_custom_people_pdf(
                entity_type="student",
                records=students,
                selected_fields=["name", "admission_number", "gender", "phone", "email", "national_id", "signature_col"],
                layout=layout,
                density="compact",
                orientation="auto",
                header_mode=header_mode,
                show_serial=True,
                compact_empty=True,
                title="Privacy Verification Report",
                cfg=_cfg(),
            )
            assert pdf_bytes.startswith(b"%PDF-")
            pages, text = _extract_pdf_text(pdf_bytes)
            assert pages >= 1
            assert "Priya Kumari" in text
            # Female raw contact details and raw Aadhaar MUST NOT appear
            assert "9876543210" not in text
            assert "priya.private@example.com" not in text
            assert "123456789012" not in text
            assert "998877665544" not in text
            # Masked Aadhaar last-4 format should be present
            assert "9012" in text
            # Page X of Y numbering stamped by canvas
            assert "Page 1 of" in text


def test_custom_pdf_teacher_and_compactness_40_rows():
    teachers = [
        {
            "id": i,
            "full_name": f"Teacher {i:02d}",
            "subject": "Mathematics" if i % 2 == 0 else "Physics",
            "qualification": "M.Sc",
            "phone": f"90000000{i:02d}",
            "email": f"t{i}@school.example",
            "national_id": f"4455667788{i:02d}",
            "status": "Active",
            "_class_assignments": ["Class 10 (Morning)"],
        }
        for i in range(1, 41)
    ]
    pdf_bytes = build_custom_people_pdf(
        entity_type="teacher",
        records=teachers,
        selected_fields=["full_name", "subject", "qualification", "phone", "status", "class_assignments"],
        layout="table",
        density="ultra",
        orientation="portrait",
        header_mode="minimal",
        show_serial=True,
        title="Dense Faculty Directory",
        cfg=_cfg(),
    )
    assert pdf_bytes.startswith(b"%PDF-")
    pages, text = _extract_pdf_text(pdf_bytes)
    assert pages <= 2, f"Expected ultra-compact 40-row table to fit on 1-2 pages, got {pages}"
    assert "Teacher 01" in text
    assert "Teacher 40" in text
    assert "445566778801" not in text


def test_admission_form_pdf_fits_single_page():
    pdf_bytes = build_admission_form_pdf(
        {
            "admission_number": "ADM-123",
            "name": "Aarav Singh",
            "father_name": "Vikram Singh",
            "mother_name": "Sunita Singh",
            "gender": "Male",
            "school_class": "Class 12",
            "batch": "Evening",
            "phone": "9876500001",
            "email": "aarav@example.com",
            "national_id": "123412341234",
            "address_line": "Station Road",
            "district": "Patna",
            "state": "Bihar",
            "postal_code": "800001",
        },
        _cfg(),
    )
    assert pdf_bytes.startswith(b"%PDF-")
    pages, _ = _extract_pdf_text(pdf_bytes)
    assert pages == 1


def test_print_studio_routes_auth_and_rendering(tmp_path, monkeypatch):
    app, ids = _setup_app_and_data(tmp_path, monkeypatch)
    client = app.test_client()

    # Unauthenticated must be redirected to login
    r_unauth = client.get("/admin/print-studio")
    assert r_unauth.status_code in (302, 401, 403)

    # Authenticate as admin via real login flow
    r_login = client.post(
        "/login",
        data={"role": "admin", "username": "print_admin", "password": "PrintAdmin#2026"},
        follow_redirects=False,
    )
    assert r_login.status_code == 302

    # Studio builder GET pages
    r_stu = client.get("/admin/print-studio?entity=student")
    assert r_stu.status_code == 200
    assert b"Print Studio" in r_stu.data

    r_tch = client.get(f"/admin/print-studio?entity=teacher&scope=selected&ids={ids['t1_id']},{ids['t2_id']}")
    assert r_tch.status_code == 200
    assert b"Dr. Meera Iyer" in r_tch.data

    # Render HTML preview for multiple selected students via POST
    r_html = client.post(
        "/admin/print-studio/render",
        data={
            "entity": "student",
            "scope": "selected",
            "ids": [str(ids["s1_id"]), str(ids["s2_id"])],
            "fields": ["name", "admission_number", "gender", "phone", "email", "national_id"],
            "layout": "dossier",
            "density": "compact",
            "orientation": "auto",
            "header_mode": "full",
            "compact_empty": "1",
            "output": "html",
            "csrf_token": "should-not-leak-to-pdf-url",
        },
    )
    assert r_html.status_code == 200
    body = r_html.get_data(as_text=True)
    assert "Priya Sharma" in body
    assert "Arjun Verma" in body
    # Privacy masking in HTML print preview
    assert "9876543210" not in body
    assert "priya@secret.example" not in body
    assert "123456789012" not in body
    # Download PDF link preserves BOTH IDs and omits csrf_token
    expected_ids = f"{ids['s1_id']},{ids['s2_id']}"
    assert expected_ids in body or f"{ids['s1_id']}%2C{ids['s2_id']}" in body
    assert "should-not-leak-to-pdf-url" not in body

    # Render PDF for single teacher
    r_pdf = client.post(
        "/admin/print-studio/render",
        data={
            "entity": "teacher",
            "scope": "selected",
            "ids": str(ids["t1_id"]),
            "fields": ["full_name", "subject", "qualification", "class_assignments", "national_id"],
            "layout": "cards",
            "density": "compact",
            "orientation": "portrait",
            "header_mode": "minimal",
            "output": "pdf",
        },
    )
    assert r_pdf.status_code == 200
    assert r_pdf.mimetype == "application/pdf"
    assert r_pdf.data.startswith(b"%PDF-")
    _, pdf_text = _extract_pdf_text(r_pdf.data)
    assert "Dr. Meera Iyer" in pdf_text
    assert "Class 10 (Morning)" in pdf_text
    assert "234567890123" not in pdf_text

    # Verify entry-point pages render with Print Studio links
    r_dossier = client.get(f"/admin/students/{ids['s1_id']}")
    assert r_dossier.status_code == 200
    assert b"/admin/print-studio" in r_dossier.data

    r_roster = client.get("/admin/students/print-list")
    assert r_roster.status_code == 200
    assert b"/admin/print-studio" in r_roster.data

    r_fac = client.get("/admin/faculty?show_all=1")
    assert r_fac.status_code == 200
    assert b"asPrintSelectedFaculty" in r_fac.data
