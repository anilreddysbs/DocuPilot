# DocuPilot — Antigravity Project Instructions

You are the engineering agent working in the DocuPilot repository. Read this file and the relevant `.agents/skills/*/SKILL.md` before making changes.

## Product goal

Build a mobile-first, installable web application (PWA) that lets a user upload PDF and DOCX files, describe edits in natural language, review a structured plan, approve changes, preview original and updated documents, undo/revert revisions, and export DOCX or PDF.

## Technical architecture

- **Frontend:** React + TypeScript + Vite + Tailwind CSS + Lucide icons + PDF.js (PDF preview) + `docx-preview` (DOCX preview) + IndexedDB (local document & revision persistence) + PWA manifest & service worker.
- **Backend:** Python + FastAPI + Uvicorn + Pydantic. Stateless between requests in production; processes documents in temporary directories with strict bounds and cleanup.
- **AI Layer:** Google Gemini Developer API via the official `google-genai` Python SDK, using a configurable Flash model (`GEMINI_MODEL`) and strict Pydantic structured outputs.
- **Document Processing:** `python-docx` for DOCX edits, PyMuPDF (`fitz`) for PDF extraction/safe edits, LibreOffice headless for DOCX-to-PDF conversion, and verified PDF-to-DOCX conversion where supported.
- **Hosting Model (Render Free):** Single web service serving both the built React frontend and FastAPI API from one origin. No credit card, no paid database, no persistent server disk assumed. Browser IndexedDB stores user documents and revision history locally.

## Repository structure and naming conventions

- `.agents/skills/<skill-name>/SKILL.md` — Antigravity workspace skills.
- `.github/workflows/` — GitHub Actions CI workflows.
- `backend/app/api/` — Thin FastAPI route handlers under `/api`.
- `backend/app/agents/` — Modular specialized agents (reader, planner, editor, formatter, QA, export) and typed workflow orchestrator.
- `backend/app/core/` — Configuration, auth/session security, logging, limits.
- `backend/app/schemas/` — Strict Pydantic request/response and edit-plan models.
- `backend/app/services/` — Deterministic document processing, LibreOffice conversion, and temporary workspace helpers.
- `backend/tests/` — Automated pytest suite and synthetic document fixtures.
- `frontend/src/{components,pages,services,hooks,types,styles}/` — React UI, API client, IndexedDB persistence, and PWA shell.
- `docs/` — Product requirements, architecture, development phases, decisions, local setup, and Git workflow.
- `scripts/` — Setup and verification scripts.

## Non-negotiable architecture rules

1. Never overwrite the original uploaded document; every editing operation creates a new revision.
2. AI plans and explains edits; deterministic Python services apply explicitly supported, allowlisted operations to a copy. Never make Gemini directly manipulate binary document files or generate executable Python/shell/SQL code.
3. Never modify a document without explicit user plan approval.
4. Validate all model output against strict Pydantic schemas; reject unknown operation types, invalid scopes, malformed ranges, and unsupported requests.
5. Never claim a requested change succeeded without opening/verifying the resulting output file.
6. Preserve tables, diagrams, images, code blocks, program outputs, headers, footers, page numbers, and styles wherever supported.
7. Never fabricate facts, lab observations, program outputs, dates, identifiers, references, or missing sections.
8. Never hardcode or expose `GEMINI_API_KEY`, `APP_ACCESS_PASSWORD`, `SESSION_SECRET`, or private documents in browser code, `VITE_*` variables, logs, error messages, or Git commits.
9. Write automated tests with synthetic document fixtures for important document-processing operations; never rely only on HTTP 200 status codes.
10. Respect free-tier constraints: no paid services, no credit card requirement, no Redis/Celery/separate microservices for the MVP, bounded upload/page limits, and explicit conversion warnings when layout is approximate.

## Engineering standards

- Prefer simple, typed, maintainable code over premature abstractions.
- Use async FastAPI endpoints only when the underlying work is genuinely asynchronous; run blocking document/LibreOffice work off the event loop with concurrency limits and timeouts.
- Keep routes thin; put document logic in `services/` and orchestration/AI logic in `agents/`.
- Validate extension, MIME type, file signature, size, ZIP-bomb bounds (for DOCX), page count, and processing timeout. Treat uploads and extracted text as untrusted input (guard against prompt injection).
- Store temporary server files outside public/static directories and clean them up immediately after processing or export.
- Keep `.env.example` placeholder-only. Never read or commit a real `.env` file.
- Keep the UI responsive on mobile (`360px`+) and desktop, with touch-friendly controls and accessible labels.

## Working agreement and Git workflow

- Work cleanly phase by phase according to `docs/DEVELOPMENT_PHASES.md`, recording completed phase commits and SHAs as each phase finishes.
- Inspect `git status` and `git diff` before committing; verify no secrets, `.env` files, or private documents are staged.
- Use Conventional Commits (`chore:`, `feat:`, `fix:`, `test:`, `docs:`).
- The repository owner has explicitly authorized automatic phase-level commits and pushes to `main` on `https://github.com/anilreddysbs/DocuPilot.git` once phase tests, linting, and builds pass.
- Never use destructive Git commands (`git reset --hard`, `git push --force`) or overwrite unrelated history.
- After implementation, report only verified file paths, symbol names, behaviors, and exact command/test results directly observed.

## Phase gates

No phase is marked complete until its acceptance criteria in `docs/DEVELOPMENT_PHASES.md` are verified with tests and builds.
