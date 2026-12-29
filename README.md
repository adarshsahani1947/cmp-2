# Coaching Management Portal (`v0.1.0-alpha` — Initial Release)

> **⚠️ Non-Production Notice:** This is an **initial alpha release (`v0.1.0-alpha`)** intended for evaluation, local use, and controlled pilots. It is **not yet certified for high-stakes or unrestricted production deployment**. Review the security configuration, change all default credentials, and keep regular offline backups before exposing it to users.

A lightweight, multi-role **Coaching Management Portal** built with **Flask**, **SQLite** (dual-database architecture separating core institute data from the examination question bank), and a responsive **Electric Indigo SaaS UI** with **Light/Dark Mode** and **English/Hindi** support.

---

## Key Features (Actual Implemented Capabilities)

- **Four Role-Isolated Workspaces:**
  - **Administrator:** Students, admissions & approval queue, faculty & granular permissions, color-coded attendance, 12-month fee ledger & QR receipts, offline exams & randomized seating, admit cards, notices, transport/bus routes, appearance & modular service settings, Control Center feature flags, and audit logs.
  - **Faculty / Teacher:** Assigned classes & batches, daily attendance register, marks entry (attendance-coupled & assignment-scoped), fee collection (when permitted), mock tests & question bank, notices, and personal payouts.
  - **Student:** Academic overview, digital ID card, attendance summary, fee ledger & QR receipts, released admit cards, session-wise marksheets & re-evaluation requests, and bilingual CBT mock tests.
  - **Developer Console (`/developer/login`):** Restricted technical diagnostics, read-only SQL explorer (SQLite `set_authorizer()` enforced + sensitive PII/secret tables blocked and columns redacted), cache stats/flush, integrity check, security self-audit, Principal Bridge (requires independent Admin MFA + expiry grant), and online backups.
- **Unique 5-Digit Admission Numbers (`YYNNN`):** Atomic, concurrency-safe `TEXT` admission numbers preserving leading zeros (e.g., `26001`–`26999`).
- **Dedicated Examination Database, Bilingual CBT Engine & JSON Paper Loader:**
  - Separate SQLite database (`storage/as_exams.sqlite3`) for question bank, tests, sections, attempts, answers, and analytics.
  - **Guest Examination Portal:** Verify via 5-digit Admission No + Date of Birth (or Walk-In Guest mode) → Candidate Confirmation → Eligible Tests → 2-Step Instructions & Language Selection → Live CBT Runner.
  - **Mobile-First Pinned Bottom Action Bar:** Live CBT (`Prev`, `Mark for Review & Next`, `Clear Response`, `Save & Next →`) and Review/Solutions (`← Previous`, `Re-attempt Questions`, `Next →`) action bars stay permanently pinned to the bottom of mobile viewports with safe-area padding and 44px touch targets so mobile users never have to scroll after each question.
  - **JSON Question Paper Loader & HTML Review (`/mocktest/ai-import/load-json`):** Loading any `.json` question paper renders a full HTML review view showing **all questions**, **all options** (correct option(s) already selected/checked and highlighted), **tables**, **paragraphs/passages/essays**, **safe images/diagrams**, and **explanations** with `[AI Generated]` badges — plus one-click **Download Standalone Offline HTML** and **Save Draft to Exam DB**.
  - **Upgraded AI PDF-to-JSON Prompt:** Instructs external AI tools to convert uploaded PDFs into JSON containing all questions, options, tables, passages/essays, and images/diagrams — preserving PDF answers/explanations verbatim or generating missing ones marked `[AI Generated]`.
  - **Supported Bulk Import Formats:** `.json`, standalone `.html` (with embedded `#cmp-question-paper-json`), `.csv`, and `.xlsx` (with zip-bomb protection). *(DOCX import is not implemented.)*
  - **Result Analytics:** Score distribution SVG, rank, accuracy, top rankers, and solution review.
- **Offline Exams & Same-Line Class Seating:**
  - Multi-room seating generator supporting custom rows, columns, and students per bench (`class_seat_line_same_col`, `class_bench_col_line`, mixed anti-adjacent, gender policies), bench slips, offline sign-in rosters, and QR-verified admit cards.
- **Fee Ledger, Instant Receipt Popup & WhatsApp Sharing:**
  - 12-month fee matrix & defaulter ledger, 1-up / 2-up / 3-up / combined Student+Office A4 PDF receipts with QR verification tokens (`verify_token` required).
  - Post-payment modal with print and direct `wa.me` WhatsApp share link options (masked/disabled for female students per privacy policy). *(Automated Twilio/SMS gateway webhooks are not bundled.)*
- **Hybrid AI Assistant (`VidyaAI Copilot`, Hindi Default):**
  - Deterministic zero-`eval` math/reasoning solver + live multi-source lookup (**Hindi Wikipedia**, **English Wikipedia**, **Wikidata**, **DuckDuckGo**, **Dictionary API**) + optional configured LLM key (`gemini`, `groq`, `openrouter`, `github`, or `custom`).
  - Zero-key third-party open-model fallback (`text.pollinations.ai`) is **opt-in and disabled by default** (`ai_free_open_llm = "0"`).
  - Active-exam lock blocks AI assistance while a live exam is in progress (fails closed on DB error).
- **Security & Storage Hardening (`v0.1.0-alpha`):**
  - Uploaded photos and signatures are stored outside `/static/` in `storage/private_photos/` and served through authenticated `serve_private_media` checks with `sensitive_access_audit` logging for private documents.
  - PBKDF2-SHA256 password hashing, encrypted PII (`national_id`) & MFA secrets (`pending_secret_enc` staging), CSRF protection, CSP headers, single-active-session enforcement (fail closed), rate limiting, CRLF-safe SMTP w/ TLS certificate verification, SSRF & redirect blocking on outbound requests, and SQLite append-only triggers on `audit_events` and `sensitive_access_audit`.

## Known Limitations (Initial Alpha Release)
- **Single-node SQLite:** Not designed for multi-instance horizontal scaling or high concurrent write loads without migrating to PostgreSQL.
- **SMS / WhatsApp:** Email OTP requires configured SMTP credentials; SMS supports Fast2SMS / custom HTTPS webhook (Twilio is not bundled). Without configured providers, OTP delivery fails closed outside explicit non-production test mode.
- **Audit Log Protection:** SQLite triggers prevent accidental `UPDATE`/`DELETE` via normal app queries, though anyone with direct filesystem write access to the `.sqlite3` file can modify it.
- **E2E Browser Tests:** Playwright-based tests in `tests/e2e/` require installing Playwright separately.

---

## Quick Start & Installation

See [INSTALLATION.md](INSTALLATION.md) for the complete guide.

### 1. Local Machine (macOS / Linux / Windows PowerShell)
```bash
git clone https://github.com/adarshsahani1947/coaching-management-portal.git
cd coaching-management-portal
python3 -m venv .venv
source .venv/bin/activate   # Windows: .\.venv\Scripts\Activate.ps1
python install.py --install-deps --env development
python run.py
```

### 2. PythonAnywhere (No Virtualenv)
> **Step-by-step guide:** [PYTHONANYWHERE_SETUP.md](PYTHONANYWHERE_SETUP.md)

```bash
git clone --depth 1 https://github.com/adarshsahani1947/coaching-management-portal.git
cd coaching-management-portal
pip3 install --user --no-cache-dir -r requirements.txt
python3 install.py
```

### 3. Linux VPS (Gunicorn)
```bash
python3 -m venv .venv
source .venv/bin/activate
python install.py --install-deps --env production
pip install gunicorn
gunicorn -w 2 -b 0.0.0.0:8000 wsgi:application
```

---

## Running Automated Tests
```bash
.venv/bin/pytest -q --ignore=tests/e2e/test_portal_e2e.py
```

## License & Credits
Built by **Adarsh Sahani** — Coaching Management Portal `v0.1.0-alpha` (Initial Release — Not for Production).
