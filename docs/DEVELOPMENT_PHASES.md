# Development Phases and Acceptance Criteria

Implement one phase at a time in sequence, verifying tests, builds, and Git hygiene before moving to the next phase.

## Phase 0 — Repository recovery and foundation

- [x] `.git` metadata recovered and verified (`git status`, `git fsck`).
- [x] Product, architecture, decisions, local setup, and Git workflow documentation completed.
- [x] Antigravity `AGENTS.md` and all seven skills validated.
- [x] Secret-safe `.gitignore`, `.env.example`, and CI skeleton configured.
- [x] Local prerequisites checked (`git`, `python`, `node`/`npm`, `soffice`).
- [x] Initial foundation committed and pushed to `origin main` (`1ea1739b55dacf7fd2362245becd75dab3231950`).

## Phase 1 — Application foundation

Scope:
- FastAPI app with `/api/health`, `/api/config`, `/api/auth/login`, `/api/auth/logout`, `/api/auth/session`.
- Shared-password session authentication (fail closed in production if secrets are missing; login rate limiting).
- React + Vite + TypeScript + Tailwind CSS responsive SaaS workspace shell.
- Typed API client, global error handling, loading states.

Acceptance:
- [x] FastAPI starts and health/auth endpoints respond properly (`6 passed` pytest + live uvicorn smoke test).
- [x] React builds cleanly and connects to backend (`eslint`, `vitest`, `tsc -b && vite build`).
- [x] Login works; invalid credentials are rejected.
- [x] Mobile layout renders cleanly; no secrets are committed.
- Committed & pushed to `main` (`5aa019469cfa70e5d346c1ea409ec540641a7e8a`).

## Phase 2 — Document upload, reading and preview

Scope:
- Drag-and-drop & browse upload for PDF/DOCX with type, signature, and size validation.
- Document Reader Agent: DOCX paragraphs/tables/headings/headers/footers; PDF page count/text/block positions/searchable vs scanned detection.
- Stable block IDs for editable elements.
- Actual browser previews (`PDF.js` for PDF, `docx-preview` for DOCX).
- IndexedDB browser persistence for uploaded documents.

Acceptance:
- [x] DOCX and searchable PDF upload and preview work (`11 passed` backend pytest + `docx-preview` & `pdfjs-dist` frontend).
- [x] Scanned PDF is explicitly detected; invalid files are rejected.
- [x] Page count is accurate; browser refresh preserves uploaded documents via IndexedDB.
- Committed & pushed to `main` (`26297dc9f846024bddf4b807d554c7e8fa94e6cf`).

## Phase 3 — Gemini integration and AI planning

Scope:
- `google-genai` integration using backend `GEMINI_API_KEY` and configurable `GEMINI_MODEL`.
- Instruction Planner Agent with Pydantic-validated structured plans, timeouts, retries, rate-limit handling.
- Prompt Planner UI showing operations, targets, old/new text, expected matches, risks, unsupported operations, and per-operation/whole-plan approval.
- Multi-instruction support with duplicate/conflict detection.

Acceptance:
- [x] Missing API key yields clear warning/error; tests mock Gemini responses (`15 passed` pytest + `2 passed` Vitest).
- [x] Invalid model outputs are safely rejected; approval is required before editing.
- Committed & pushed to `main` (`e14e1267a29acecb2de1016bdb76c43703591609`).

## Phase 4 — DOCX editing engine

Scope:
- Run-preserving DOCX Content Editing & Formatting Agents (`python-docx`).
- Exact/repeated replacement, paragraph rewrite, grammar/spelling correction, headings, font/size, alignment, spacing, margins, headers/footers, table cells.
- Protected program code/output guardrails and copy-on-edit revision creation.

Acceptance:
- [x] Representative synthetic DOCX tests pass for multi-run text, tables, headers/footers, formatting retention, protected sections, and original byte-for-byte integrity (`17 passed` pytest).
- Committed & pushed to `main` (`7b1c2b87013721e48eb278602bcc1baffdd8def6`).

## Phase 5 — PDF editing and format conversion

Scope:
- PyMuPDF text extraction/search, bounding-box-checked replacement (reject overflowing replacements), safe page removal/reordering, metadata inspection.
- Scanned PDF handling (clear unsupported explanation unless OCR viable).
- LibreOffice headless DOCX-to-PDF conversion with timeout/temp cleanup/concurrency limit; verified PDF-to-DOCX (`pdf2docx`) with layout warnings.

Acceptance:
- [x] Automated tests cover safe/overflowing PDF replacements, output integrity, LibreOffice DOCX-to-PDF, `pdf2docx` PDF-to-DOCX, and temporary file cleanup (`21 passed` pytest).
- Committed & pushed to `main` (`e8002d0538624407ca6991546dda7a55928b9b88`).

## Phase 6 — Document workspace, live preview and versioning

Scope:
- Complete desktop (side-by-side) and mobile (tabbed) document workspace.
- Live revision creation, IndexedDB persistence, re-rendered preview, undo/restore/compare/delete revisions, and diff visualization.

Acceptance:
- [x] Preview updates after edit, original stays untouched, undo and reload persistence work, mobile tabs and diff view work accurately (`3 passed` Vitest + `vite build`).
- Committed & pushed to `main` (`eab190c43b6aec39ecdc19c3f88f8b97057e4c4c`).

## Phase 7 — Export, mobile PWA and user experience

Scope:
- Verified DOCX/PDF downloads with sensible names and progress/error handling.
- PWA manifest, service worker, icons, offline app shell (clearly noting AI requires connectivity).
- Recent documents, rename/delete/clear all data, storage usage info, and privacy notice.

Acceptance:
- [x] Exported DOCX/PDF files open validly, PWA manifest/service worker/offline shell work, mobile UX and data deletion work (`21 passed` pytest, `4 passed` Vitest, `vite build`).
- Committed & pushed to `main` (`356abd27ea6162cc8ed7d7a307a6b7990e57321a`).

## Phase 8 — Security, testing and release hardening

Scope:
- Comprehensive backend (`pytest`), frontend (`Vitest` + RTL), and E2E (`Playwright` where available) tests.
- Security audit (auth, cookies, CORS, CSRF/origin, upload/ZIP-bomb limits, path traversal, rate limits, temp cleanup, secrets).
- Complete GitHub Actions CI pipeline.

Acceptance:
- [x] All tests, linters, type checks, security checks, and production builds pass without skipped/disabled failing tests (`23 passed` pytest, `4 passed` Vitest, `ruff`, `eslint`, `vite build`, bundle secret scan).
- Committed & pushed to `main` (`ea6e55b1ceb3647639e2ab0088ff4fdf8edc0d38`).

## Phase 9 — Deployment to Render Free

Scope:
- Verify Render Free no-card/no-billing documentation.
- Multi-stage `Dockerfile`, `render.yaml`, single-origin static + API serving, resource limits, secure cookies.
- Local Docker test and Render Free deployment + live mobile/API smoke test.

Acceptance:
- [x] Render Free no-card/no-billing documentation verified; multi-stage `Dockerfile`, `render.yaml`, and single-origin production serving configured & tested (`25 passed` pytest, `4 passed` Vitest).
- [ ] Local Docker build (Docker CLI not installed locally) and live Render Free provisioning (requires interactive Render account login & user secrets `APP_ACCESS_PASSWORD` + `GEMINI_API_KEY`).
