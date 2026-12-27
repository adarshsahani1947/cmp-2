"""
Tests for Institute Appearance & Color Theme Settings (`/admin/appearance`)
and Per-User Personal Color Theme Picker (`/api/appearance/preference`).
"""

from __future__ import annotations

from pathlib import Path

import pytest


@pytest.fixture()
def theme_env(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "main_theme.sqlite3"
    exam_db_file = tmp_path / "exam_theme.sqlite3"
    monkeypatch.setenv("AS_DB_PATH", str(db_file))
    monkeypatch.setenv("EXAM_DB_PATH", str(exam_db_file))
    monkeypatch.setenv("INITIAL_ADMIN_USERNAME", "adm_thm")
    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "StrongAdmin#2026!")
    monkeypatch.setenv("CODER_USERNAME", "dev_thm")
    monkeypatch.setenv("CODER_PASSWORD", "StrongDev#2026!")
    monkeypatch.delenv("AS_ENV", raising=False)
    monkeypatch.delenv("PYTHONANYWHERE_DOMAIN", raising=False)

    from app.factory import create_app
    from app.database.schema import get_db_connection
    from app.core.security import hash_password

    app = create_app({"TESTING": True, "WTF_CSRF_DISABLED": True})
    conn = get_db_connection(str(db_file))
    try:
        conn.execute(
            "INSERT INTO students (username, password_hash, name, school_class, batch, roll_number, admission_number, dob, address_line, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("stu_thm1", hash_password("Student1#2026"), "Aarav Theme", "Class 12", "Morning", "101", "26301", "2008-05-14", "Banwaripur", "Active"),
        )
        conn.execute(
            "INSERT INTO students (username, password_hash, name, school_class, batch, roll_number, admission_number, dob, address_line, status) VALUES (?,?,?,?,?,?,?,?,?,?)",
            ("stu_thm2", hash_password("Student2#2026"), "Meera Theme", "Class 12", "Morning", "102", "26302", "2008-08-10", "Banwaripur", "Active"),
        )
        s1_id = conn.execute("SELECT id FROM students WHERE username='stu_thm1'").fetchone()["id"]
        s2_id = conn.execute("SELECT id FROM students WHERE username='stu_thm2'").fetchone()["id"]
        adm_id = conn.execute("SELECT id FROM admins LIMIT 1").fetchone()["id"]
        conn.commit()
    finally:
        conn.close()
    return app, adm_id, s1_id, s2_id


def _login(client, role: str, uid: int, username: str, name: str):
    with client.session_transaction() as sess:
        sess.clear()
        if role == "admin":
            sess["admin_logged_in"] = True
            sess["admin_id"] = uid
            sess["admin_username"] = username
            sess["admin_name"] = name
        else:
            sess["student_id"] = uid
            sess["student_username"] = username
            sess["student_name"] = name


def test_admin_color_theme_applies_globally_and_sanitizes_css_injection(theme_env):
    app, adm_id, s1_id, s2_id = theme_env
    c_adm = app.test_client()
    c_s1 = app.test_client()
    c_s2 = app.test_client()
    _login(c_adm, "admin", adm_id, "adm_thm", "Admin")
    _login(c_s1, "student", s1_id, "stu_thm1", "Aarav Theme")
    _login(c_s2, "student", s2_id, "stu_thm2", "Meera Theme")

    # 1. Admin saves Emerald preset + custom teal sidebar & hex colors + allows user overrides
    r_save = c_adm.post(
        "/admin/appearance",
        data={
            "theme_mode": "light",
            "theme_preset": "emerald",
            "theme_primary": "#059669",
            "theme_secondary": "#5e35f2",
            "theme_accent": "#34d399",
            "theme_sidebar": "#047857",
            "theme_bg": "#ecfdf5",
            "theme_radius": "14",
            "theme_font": "inter",
            "theme_spacing": "comfortable",
            "theme_sidebar_state": "expanded",
            "theme_allow_user_override_present": "1",
            "theme_allow_user_override": "1",
        },
        follow_redirects=True,
    )
    assert r_save.status_code == 200
    adm_html = r_save.get_data(as_text=True)
    assert 'id="cmpDynamicThemeStyle"' in adm_html
    assert "--primary: #059669;" in adm_html
    assert "--sidebar-from: #047857;" in adm_html
    assert 'data-allow-user-theme="1"' in adm_html

    # Student 1 & Student 2 both inherit institute Emerald theme AND see the personal theme picker!
    r_s1 = c_s1.get("/student/dashboard")
    assert r_s1.status_code == 200
    s1_html = r_s1.get_data(as_text=True)
    assert "--primary: #059669;" in s1_html
    assert 'id="cmpUserThemeBtn"' in s1_html
    assert 'id="cmpUserThemeModal"' in s1_html

    # 2. Student 1 sets their own personal Rose + custom hex theme
    r_pref = c_s1.post(
        "/api/appearance/preference",
        json={"theme_preset": "rose", "custom_primary": "#e11d48", "custom_sidebar": "#9f1239"},
    )
    assert r_pref.status_code == 200
    assert r_pref.get_json()["ok"] is True

    # Student 1 toggles Dark Mode -> MUST preserve their custom rose color (merge behavior)
    r_dark = c_s1.post("/api/appearance/preference", json={"theme_mode": "dark"})
    assert r_dark.status_code == 200
    eff_s1 = r_dark.get_json()["effective"]
    assert eff_s1["theme_mode"] == "dark"
    assert eff_s1["theme_primary"] == "#e11d48"
    assert eff_s1["theme_sidebar"] == "#9f1239"

    # Student 1 sees their own color, while Student 2 still sees Institute Emerald
    s1_after = c_s1.get("/student/dashboard").get_data(as_text=True)
    s2_after = c_s2.get("/student/dashboard").get_data(as_text=True)
    assert "--primary: #e11d48;" in s1_after
    assert 'data-theme="dark"' in s1_after
    assert "--primary: #059669;" in s2_after
    assert "#e11d48" not in s2_after

    # Student 1 resets back to institute default
    r_reset = c_s1.post("/api/appearance/preference", json={"reset": True})
    assert r_reset.status_code == 200
    assert r_reset.get_json()["effective"]["theme_primary"] == "#059669"

    # 3. Admin unchecks "Allow users to set their own color theme" AND attempts CSS injection
    r_lock = c_adm.post(
        "/admin/appearance",
        data={
            "theme_mode": "light",
            "theme_preset": "sky",
            "theme_primary": "red; } body { display: none; }",
            "theme_sidebar": "javascript:alert(1)",
            "theme_allow_user_override_present": "1",
            # Checkbox intentionally omitted -> MUST disable user overrides!
        },
        follow_redirects=True,
    )
    assert r_lock.status_code == 200
    locked_html = r_lock.get_data(as_text=True)
    assert "body { display: none; }" not in locked_html
    assert "javascript:alert" not in locked_html
    assert "--primary: #0284c7;" in locked_html  # Fell back safely to Sky preset hex
    assert 'data-allow-user-theme="0"' in locked_html

    # Student 1 is now blocked (403) from setting personal theme and picker is hidden
    r_s1_blocked = c_s1.post("/api/appearance/preference", json={"theme_preset": "amber"})
    assert r_s1_blocked.status_code == 403
    s1_locked_html = c_s1.get("/student/dashboard").get_data(as_text=True)
    assert 'id="cmpUserThemeBtn"' not in s1_locked_html
    assert "--primary: #0284c7;" in s1_locked_html
