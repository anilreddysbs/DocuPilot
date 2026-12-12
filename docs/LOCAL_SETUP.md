# Local Development Setup — DocuPilot

## Prerequisites

- **Git** (`2.40+`)
- **Python** (`3.12+`; verified with `Python 3.13.7` via `python`)
- **Node.js** (`22 LTS` recommended) and **npm**
- **LibreOffice** (for DOCX-to-PDF conversion; on Windows typically `C:\Program Files\LibreOffice\program\soffice.exe`)

Run the prerequisite checker from the repository root in PowerShell:

```powershell
.\scripts\check-prerequisites.ps1
```

## 1. Environment Variables

Copy the template to a local `.env` file (never commit `.env`):

```powershell
Copy-Item .env.example .env
```

Set at minimum for local development:

- `APP_ACCESS_PASSWORD` — local login password for testing the auth gate
- `SESSION_SECRET` — random signing secret for session cookies
- `GEMINI_API_KEY` — your Google AI Studio / Gemini Developer API key (backend-only)
- `GEMINI_MODEL` — e.g. `gemini-4-hydrogen` (or another supported Gemini Flash model)
- `LIBREOFFICE_PATH` — optional if `soffice` is already on `PATH` or installed at `C:\Program Files\LibreOffice\program\soffice.exe`

## 2. Backend Setup (Available starting Phase 1)

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r backend\requirements.txt
uvicorn app.main:app --app-dir backend --reload --port 8000
```

Run backend tests:

```powershell
pytest backend\tests
```

## 3. Frontend Setup (Available starting Phase 1)

```powershell
cd frontend
npm install
npm run dev
```

Run frontend checks:

```powershell
cd frontend
npm run lint
npm test
npm run build
```

## 4. Notes on Local Data & Privacy

- Uploaded files and revisions are persisted in your browser's **IndexedDB** and never committed to Git.
- Temporary backend processing files are stored under `DOCPILOT_TEMP_DIR` (ignored by Git) and cleaned up automatically.
