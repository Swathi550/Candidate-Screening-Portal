# ALTOS Technologies — HR Candidate Verification & Interview Portal

An interactive, 100% local HR screening and candidate verification web application powered by a 3D animated female HR avatar (**Anika**), rule-based detail validation, and a dedicated Admin Console.

---

## Key Features

- **Interactive 3D HR Avatar**
  - Real-time Three.js WebGL character (`female_avatar.glb`) with shader-driven lip-sync, eye blinking, head nodding, and breathing animations.
  - Local female voice synthesis via the browser's Web Speech API with automatic fallback to local Windows `System.Speech` (`/api/tts`).
  - Live captioning, **Replay** control, and **Voice on/off** toggle.

- **Smarter Candidate Detail Checks**
  - Reviews each saved candidate field (`name`, `email`, `phone`, `address`) individually instead of treating any non-empty field as valid.
  - **Valid fields** are skipped automatically so candidates are never asked to re-confirm accurate data.
  - **Missing, wrong, or incomplete fields** trigger polite, contextual prompts and validation before saving.
  - **Unusual fields** (e.g., possible domain typos or missing PIN codes) ask the candidate for confirmation (`Yes` / `No`) before updating records.
  - Seamless transition from detail verification into the HR interview with follow-up probing on short or incomplete responses.

- **Dedicated Admin Console (`/admin`)**
  - Password-protected login (`ADMIN_PASSWORD` in `.env`) with CSRF protection on all forms.
  - **Candidates:** Add candidates, generate unique invitation access codes, launch interview links, restart sessions, or delete records.
  - **Questions & Rules:** Configure personal-detail and interview questions, ordering, validation rules (`name`, `email`, `phone`, `address`, `number`, `text`), minimum word counts, expected keywords, and custom follow-up prompts.
  - **Script & Character:** Customize company name, assistant name, greeting, instructions, and closing message.
  - **Records & Audit Logs:** Inspect saved interview answers, full detail-change history (`confirmed`, `corrected`, `rejected`), and export records as CSV (`/admin/export.csv`).

- **Zero External APIs**
  - Three.js and the 3D avatar model are bundled locally under `static/vendor/three/` and `static/models/`.
  - All validation, speech synthesis, and SQLite persistence run locally.

---

## Tech Stack

- **Backend:** Python, Flask 3.1, Flask-SQLAlchemy, SQLite
- **Frontend:** Jinja2 templates, vanilla JavaScript, Three.js (local ES module bundle)
- **Testing:** pytest

---

## Project Structure

```text
candidate-verification/
├── app/
│   ├── __init__.py       # Flask app factory & configuration
│   ├── models.py         # SQLAlchemy models (Candidate, Question, Setting, Answer, Log) & seed data
│   ├── validators.py     # Rule-based validation (name, email, phone, address, number, text)
│   ├── engine.py         # Stateful interview & detail-verification conversation engine
│   └── routes.py         # Candidate, Admin, API, CSV export, and local TTS routes
├── static/
│   ├── css/style.css     # ALTOS Technologies UI theme
│   ├── images/           # Brand logo
│   ├── js/               # 3D avatar shader animation & speech/interview controller
│   ├── models/           # Local GLB 3D character model
│   └── vendor/three/     # Local Three.js bundle
├── templates/            # base.html, home.html, verify.html, admin.html
├── tests/test_app.py     # Automated test suite
├── requirements.txt
└── run.py                # Application entry point
```

---

## Quick Start

1. **Create and activate a virtual environment**
   ```powershell
   python -m venv venv
   venv\Scripts\activate
   ```
   *(Linux/macOS: `source venv/bin/activate`)*

2. **Install dependencies**
   ```powershell
   pip install -r requirements.txt
   ```

3. **Run the application**
   ```powershell
   python run.py
   ```
   On first run, `run.py` automatically creates `.env` with a generated `SECRET_KEY` and `ADMIN_PASSWORD` and seeds the SQLite database (`instance/candidates.db`) with a sample `demo` candidate.

4. **Open in browser**
   - **Candidate Check-in:** `http://127.0.0.1:5000/` (try access code `demo`, or leave blank to register as a new candidate)
   - **Admin Console:** `http://127.0.0.1:5000/admin` (password is stored in `.env`)

---

## Running Tests

```powershell
python -m pytest -v tests/test_app.py
```
