"""Regression tests for v0.1.0-alpha hardening, JSON Paper Loader HTML review,
updated AI PDF-to-JSON prompt, opt-in Pollinations LLM, and mobile CBT sticky bottom bar."""

from __future__ import annotations

import io
import json
from pathlib import Path

from app.core.security import hash_password, is_safe_redirect
from app.database.schema import get_db_connection
from app.factory import create_app
from app.modules.ai_assistant import server_ai
from app.modules.developer.routes import _run_safe_readonly_sql
from app.services.domain import csv_safe, mask_aadhaar_value, safe_float
from app.version import APP_IS_PRODUCTION_READY, APP_VERSION
from exam_system.imports.paper_importer import (
    REUSABLE_AI_PROMPT,
    sanitize_media_url,
    validate_exam_import_json,
)


def _setup_app(tmp_path: Path, monkeypatch):
    main_db = tmp_path / "main.sqlite3"
    exam_db = tmp_path / "exams.sqlite3"
    monkeypatch.setenv("AS_ENV", "testing")
    monkeypatch.setenv("AS_DB_PATH", str(main_db))
    monkeypatch.setenv("EXAM_DB_PATH", str(exam_db))
    monkeypatch.setenv("FLASK_SECRET_KEY", "test-secret-alpha-key-1234567890")
    monkeypatch.setenv("MASTER_KEY", "test-master-alpha-key-1234567890")
    app = create_app({"TESTING": True, "WTF_CSRF_DISABLED": True})
    return app, main_db, exam_db


def test_alpha_version_metadata_and_non_prod_flag():
    assert APP_VERSION == "0.1.0-alpha"
    assert APP_IS_PRODUCTION_READY is False


def test_security_helpers_hardened():
    assert not is_safe_redirect("//evil.example/path")
    assert not is_safe_redirect("/ok\\evil")
    assert not is_safe_redirect("/ok\r\nSet-Cookie: a=1")
    assert is_safe_redirect("/admin/dashboard")

    assert safe_float("nan", 0.0) == 0.0
    assert safe_float("inf", 5.0) == 5.0
    assert safe_float("-inf", 5.0) == 5.0
    assert safe_float("12.5", 0.0) == 12.5

    assert csv_safe("=SUM(A1:A2)").startswith("'")
    assert csv_safe("  +cmd").startswith("'")
    assert csv_safe("\n=cmd").startswith("'")

    # Aadhaar masked for ALL genders by default
    assert mask_aadhaar_value("123456789012", gender="Male") == "**** **** 9012"
    assert mask_aadhaar_value("123456789012", gender="Female") == "**** **** 9012"


def test_pollinations_opt_in_disabled_by_default(tmp_path, monkeypatch):
    app, _m, _e = _setup_app(tmp_path, monkeypatch)
    with app.app_context():
        cfg = server_ai.get_ai_provider_config()
        assert cfg["free_open_llm"] is False


def test_sql_explorer_authorizer_blocks_sensitive_tables_and_writes(tmp_path, monkeypatch):
    app, main_db, _e = _setup_app(tmp_path, monkeypatch)
    with app.app_context():
        conn = get_db_connection(str(main_db))
        try:
            r_blocked = _run_safe_readonly_sql(conn, "SELECT * FROM admins LIMIT 1")
            assert r_blocked["ok"] is False
            r_blocked_dev = _run_safe_readonly_sql(conn, "SELECT * FROM developers LIMIT 1")
            assert r_blocked_dev["ok"] is False
            r_write = _run_safe_readonly_sql(conn, "DELETE FROM settings")
            assert r_write["ok"] is False
        finally:
            conn.close()


def test_ai_prompt_covers_pdf_tables_passages_images_and_ai_answers():
    p = REUSABLE_AI_PROMPT.lower()
    assert "pdf" in p
    assert "table_en" in p
    assert "passage_en" in p or "essay" in p
    assert "images" in p
    assert "ai generated" in p
    assert "answer_ai_generated" in p
    assert "explanation_ai_generated" in p


def test_json_paper_validator_and_html_loader_route(tmp_path, monkeypatch):
    app, main_db, _e = _setup_app(tmp_path, monkeypatch)

    assert sanitize_media_url("javascript:alert(1)") == ""
    assert sanitize_media_url("data:text/html,<script>alert(1)</script>") == ""
    assert sanitize_media_url("https://example.com/diagram.png").startswith("https://")
    assert sanitize_media_url("data:image/png;base64,iVBORw0KGgo=").startswith("data:image/png;base64,")

    sample = {
        "exam": {"title": "Alpha Review Test", "duration_minutes": 45, "total_marks": 4, "language": "both"},
        "questions": [
            {
                "question_number": 1,
                "question_text_en": "Read the passage and match the table:",
                "passage_en": "Sample comprehension essay paragraph for testing.",
                "table_en": {"headers": ["List I", "List II"], "rows": [["A. India", "1. New Delhi"]]},
                "images": [{"url": "data:image/png;base64,iVBORw0KGgo=", "caption": "Sample Diagram"}],
                "options": [
                    {"key": "A", "text": "Wrong Option", "is_correct": False},
                    {"key": "B", "text": "Right Option", "is_correct": True},
                    {"key": "C", "text": "Other 1", "is_correct": False},
                    {"key": "D", "text": "Other 2", "is_correct": False},
                ],
                "correct_answer": "B",
                "answer_source": "ai_generated",
                "answer_ai_generated": True,
                "explanation_en": "[AI Generated] Because B matches correctly.",
                "explanation_source": "ai_generated",
                "explanation_ai_generated": True,
            }
        ],
    }

    val = validate_exam_import_json(json.dumps(sample))
    assert val["ok"] is True
    q = val["questions"][0]
    assert q["passage_en"] == "Sample comprehension essay paragraph for testing."
    assert q["table_en"]["headers"] == ["List I", "List II"]
    assert q["images"][0]["caption"] == "Sample Diagram"
    assert q["answer_ai_generated"] is True
    assert q["explanation_ai_generated"] is True
    assert any(o["key"] == "B" and o["is_correct"] for o in q["options"])

    # Seed admin and test HTTP JSON Loader HTML view
    conn = get_db_connection(str(main_db))
    conn.execute(
        "INSERT INTO admins (username, password_hash, full_name, created_at) VALUES (?, ?, ?, ?)",
        ("alpha_adm", hash_password("StrongAlpha#2026"), "Alpha Admin", "2026-12-29 00:00:00"),
    )
    conn.commit()
    conn.close()

    client = app.test_client()
    r_login = client.post("/login", data={"role": "admin", "username": "alpha_adm", "password": "StrongAlpha#2026"}, follow_redirects=False)
    assert r_login.status_code == 302

    r_get = client.get("/mocktest/ai-import/load-json")
    assert r_get.status_code == 200
    assert b"JSON Question Paper Loader" in r_get.data

    r_load = client.post(
        "/mocktest/ai-import/load-json",
        data={
            "action": "preview",
            "json_file": (io.BytesIO(json.dumps(sample).encode("utf-8")), "sample_paper.json"),
        },
        content_type="multipart/form-data",
    )
    assert r_load.status_code == 200
    body = r_load.data.decode("utf-8")
    assert "Alpha Review Test" in body
    assert "Sample comprehension essay paragraph for testing." in body
    assert "List I" in body and "New Delhi" in body
    assert "Sample Diagram" in body
    assert "checked" in body
    assert "AI Generated" in body


def test_mobile_cbt_sticky_bottom_bar_css_and_solutions_controls():
    root = Path(__file__).resolve().parents[1]
    cbt_css = (root / "app" / "static" / "css" / "pages" / "cbt.css").read_text(encoding="utf-8")
    assert "position: fixed;" in cbt_css
    assert ".cbt-bottombar.sol-bottombar" in cbt_css
    assert "min-height: 44px;" in cbt_css
    assert "env(safe-area-inset-bottom)" in cbt_css

    sol_html = (root / "app" / "templates" / "mocktest" / "result_solutions.html").read_text(encoding="utf-8")
    assert "solPalBackdrop" in sol_html
    assert "solPalCloseBtn" in sol_html

    sol_js = (root / "app" / "static" / "js" / "pages" / "cbt_solutions.js").read_text(encoding="utf-8")
    assert "f.image_url || f.src || f.figure_src" in sol_js
