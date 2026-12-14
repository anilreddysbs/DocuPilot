# DocuPilot

**AI-assisted document editing for PDF and Word files, with change review, live preview, and export.**

DocuPilot is a mobile-first web application. A user uploads a document, describes the requested changes in natural language, reviews a structured edit plan, approves the changes, previews the resulting document, and downloads the revised file.

> Current repository status: **MVP implementation in place; deployment is not yet live.** The FastAPI backend, React PWA frontend, automated test suite, CI workflow, Dockerfile, and Render Blueprint are committed. The Phase 8 checks are documented as passing; the local Docker image build and live Render provisioning/smoke test remain outstanding.

## Product principles

1. Preserve the original file. Every edit creates a new revision.
2. Preview before download. Users can inspect changes and compare the original with the revised document.
3. AI plans; deterministic code edits. Gemini must return validated operations. Python performs supported document changes.
4. Never silently invent facts, experiment results, code output, dates, names, or missing content.
5. Support DOCX and searchable PDFs first. Scanned PDFs/OCR and more complex PDF reflow are later capabilities.
6. Be mobile-first and installable as a Progressive Web App (PWA).
7. Minimize cost and data exposure. Use the Gemini Developer API only for the text needed for a requested operation; never expose API keys in the browser.

## Implemented stack

| Area | Implemented choice |
|---|---|
| Frontend | React + Vite + TypeScript |
| UI styling | Tailwind CSS + Lucide React |
| Mobile experience | Responsive PWA (`manifest.webmanifest` + `sw.js`) |
| Document previews | PDF.js (PDF) + `docx-preview` (DOCX) |
| Backend | FastAPI + Uvicorn + Pydantic |
| AI | Gemini Developer API via `google-genai` (`gemini-3.8-flash` primary with dynamic discovery & free-tier Flash fallback) |
| Agent orchestration | Modular Python agents (`reader`, `planner`, `editor`, `formatter`, `qa`, `exporter`) with typed workflow state |
| DOCX operations | `python-docx` with run-preserving editing, formatting, tables, headers/footers, and QA tests |
| PDF extraction/operations | PyMuPDF (extraction, bounding-box-checked replacement, page ops) + `pdf2docx` (searchable PDF-to-DOCX) |
| DOCX-to-PDF conversion | LibreOffice headless |
| Persistence | Browser IndexedDB for documents/revisions; stateless backend using temporary directories |
| Deployment target | Render Free Web Service (`Dockerfile` + `render.yaml`, no credit card required) |

Do not add Redis, Celery, PostgreSQL, object storage, paid APIs, or a second orchestration framework until a concrete requirement needs it.

## Repository layout

```text
DocuPilot/
├── .agents/skills/       # Antigravity workspace skills committed to Git
├── .github/workflows/    # GitHub Actions CI checks
├── backend/              # FastAPI API, multi-agent workflow, document processors, and pytest suite
├── frontend/             # React + TypeScript PWA, IndexedDB persistence, and Vitest suite
├── docs/                 # Product, architecture, phase, local setup, decisions, and Git documentation
├── scripts/              # Local setup and validation helpers
├── AGENTS.md             # Always-on project instructions for Antigravity
├── Dockerfile            # Multi-stage build (React static bundle + Python + LibreOffice)
├── render.yaml           # Render Free Web Service Blueprint
├── .env.example          # Safe environment variable template; no secrets
└── README.md
```

## Local prerequisites

Install these on the development computer:

- Git
- Python 3.12 or newer (use the same version across local development and deployment where possible)
- Node.js 22 LTS and npm
- LibreOffice for DOCX/PDF conversion tests
- Google Antigravity IDE

Check installations in PowerShell:

```powershell
git --version
py --version
node --version
npm --version
```

## Open in Antigravity

1. Extract/open this `DocuPilot` folder on your computer.
2. In Antigravity, create a project and add this folder as the workspace/repository.
3. Ensure the agent can read the root `AGENTS.md` and `.agents/skills/` directory.
4. Start with the prompt in [`docs/ANTIGRAVITY_FIRST_PROMPT.md`](docs/ANTIGRAVITY_FIRST_PROMPT.md).
5. Ask the agent to work on one phase at a time. Review the diff and run checks before committing.

Antigravity discovers project skills in `.agents/skills/<skill-folder>/SKILL.md`. Use a skill by its slash command (for example, `/fastapi-backend`) or let Antigravity activate it based on the task. Root `AGENTS.md` contains persistent project rules.

## Local environment and secrets

Copy the placeholder template before running locally:

```powershell
Copy-Item .env.example .env
```

Add your Gemini Developer API key and local access password to `.env` on your own computer. **Never paste a real key into chat, commit it, or put it in frontend code.** `.env` is ignored by Git. The frontend calls the FastAPI backend; it never calls Gemini directly with a secret key.

See [`docs/LOCAL_SETUP.md`](docs/LOCAL_SETUP.md) for backend and frontend startup/test commands.

## Git phase workflow

- `main` is the stable branch.
- Implement a phase on a short-lived branch, e.g. `phase/01-foundation`.
- Keep commits small and meaningful; use Conventional Commit messages.
- Run relevant tests and inspect `git diff` before each commit.
- Merge/push a phase only after its acceptance criteria pass.
- Never commit `.env`, API keys, uploaded files, generated PDFs, local databases, or user documents.

See [`docs/GIT_WORKFLOW.md`](docs/GIT_WORKFLOW.md), [`docs/DEVELOPMENT_PHASES.md`](docs/DEVELOPMENT_PHASES.md), and the gated [`docs/PHASE_1_PROMPT.md`](docs/PHASE_1_PROMPT.md).

## Security and privacy

This is initially a single-user/private MVP, not a public multi-tenant service. Before exposing it to the internet, implement authentication, upload limits, file-type validation, rate limits, secure download access, cleanup/retention rules, and a privacy notice. Do not rely on an obscure URL as authentication.

## Status

- [x] Phase 0: Repository recovery and foundation (`1ea1739`)
- [x] Phase 1: Application foundation (`5aa0194`)
- [x] Phase 2: Document upload, reading and preview (`26297dc`)
- [x] Phase 3: Gemini integration and AI planning (`e14e126`)
- [x] Phase 4: Structured DOCX editing engine (`7b1c2b8`)
- [x] Phase 5: PDF editing and format conversion (`e8002d0`)
- [x] Phase 6: Document workspace, live preview and versioning (`eab190c`)
- [x] Phase 7: Export, mobile PWA and user experience (`356abd2`)
- [x] Phase 8: Security, testing and release hardening (`ea6e55b`)
- [x] Phase 9: Render Free deployment configuration (`Dockerfile`, `render.yaml`)

## Deploying on Render Free

> **Deployment status:** This repository contains the Render Blueprint, but no public DocuPilot deployment is currently claimed. Complete the local Docker build and the live smoke test after provisioning before sharing a production demo URL.

1. Sign in to [Render](https://dashboard.render.com) (no credit card required for Free Web Services).
2. Choose **New + -> Blueprint** (or **New Web Service**) and connect `https://github.com/anilreddysbs/DocuPilot`.
3. Render reads [`render.yaml`](render.yaml), builds the multi-stage [`Dockerfile`](Dockerfile), and prompts for:
   - `APP_ACCESS_PASSWORD` — your private login password
   - `GEMINI_API_KEY` — your Google AI Studio Gemini API key
4. `SESSION_SECRET` is automatically generated by Render (`generateValue: true`).
5. Once live, open the HTTPS URL on desktop or mobile and install the PWA if desired.
