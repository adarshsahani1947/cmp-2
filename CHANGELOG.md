# Changelog

All notable changes to **Coaching Management Portal** are documented in this file.

## [0.1.0-alpha] - 2026-12-29 — Initial Release (Not Production-Ready)

> **Status:** Initial alpha release for evaluation, local testing, and controlled pilots. Not certified for unrestricted production use.

### Added
- **JSON Question Paper Loader & HTML Review (`/mocktest/ai-import/load-json`):** Displays all questions from uploaded/pasted `.json` files with all options (correct option(s) already selected/checked), tables, paragraphs/passages/essays, safe images/diagrams, and explanations with `[AI Generated]` badges, plus **Download Standalone Offline HTML** and **Save Draft to Exam DB**.
- **Upgraded AI PDF-to-JSON Prompt (`REUSABLE_AI_PROMPT` & Question Bank Master Prompt):** Instructs external AI to extract all questions, options, tables, passages/essays, and images/diagrams from uploaded PDFs — preserving PDF answers/explanations verbatim or generating missing ones tagged `[AI Generated]`.
- **Mobile-Pinned CBT Action Bars:** Fixed bottom action bars (`position: fixed`, safe-area inset padding, 44px touch targets, matching scroll padding) on both the live CBT runner (`Prev`, `Mark for Review & Next`, `Clear Response`, `Save & Next →`) and Solutions Review (`← Previous`, `Re-attempt Questions`, `Next →`) plus mobile palette backdrop/close controls.
- **Core Platform:** Four role-isolated workspaces (Admin, Teacher, Student, Developer), dual SQLite architecture, atomic 5-digit `YYNNN` admission numbers, offline exam seating & QR admit cards, 12-month fee matrix & PDF receipts, color-coded attendance, hybrid AI assistant (Hindi default), and `install.py` installer.

### Security & Hardening
- Moved uploaded photos/signatures from `app/static/uploads/photos/` to `storage/private_photos/` behind authenticated media checks and `sensitive_access_audit` logging.
- Hardened SQLite Developer SQL Explorer with `set_authorizer()`, expanded blocked tables & redacted PII/secret columns, required independent Admin MFA & request-time expiry checks for Principal Bridge, disabled log clearing, and fixed `_build_security_audit()`.
- Staged MFA enrollment secrets in `pending_secret_enc` so active MFA is never disabled prior to confirmation.
- Made session revocation and single-session validation fail closed; deactivated teachers/students lose access immediately; password changes in Admin, Teacher, and Developer profiles require `current_password`.
- Made Pollinations third-party LLM fallback opt-in (disabled by default); blocked HTTP redirects on outbound AI/SMS calls; delimited untrusted web snippets; locked `_GK_CACHE`; enforced `ai_assistant` feature flag for guests; failed closed on active-exam AI lock errors; restricted `/ai/api/download-pack` to admins.
- Hardened OTP/notifications: removed unsalted SHA-256 fallback, enforced TLS certificate verification (`ssl.create_default_context()`), CRLF header rejection, DNS global-IP SSRF checks, fail-closed delivery status, and atomic `verify_otp` updates.
- Fixed `safe_float()` (`math.isfinite`), `csv_safe()`, Aadhaar default masking, atomic `status='Pending'` approval guards, `national_id` encryption in student forms/edits, `get_teacher_permissions()` fail-closed default, `build_marks_sheet()`/`save_marks_entries()` authorization, `review_marks_change_request()` terminal-state guard, receipt number uniqueness, API v1 rate limits & batch scoping, XLSX zip-bomb limits, CSV export formula neutralization, `math_render.js` recursion cap, `app.js` same-origin CSRF URL parsing, `control_center.html` DOM XSS escaping, and `cbt_solutions.js` `image_url` resolution.
- Added SQLite triggers preventing `UPDATE`/`DELETE` on `audit_events` and `sensitive_access_audit`.
- Hardened `scripts/backup_database.py` (`0600` permissions), `scripts/restore_database.py` (required checksum verification & atomic replace), `scripts/check_database_integrity.py` (read-only URI), `scripts/seed_load_test_data.py` (production guard), and `install.py` (`0600` atomic secret creation & newline sanitization).
