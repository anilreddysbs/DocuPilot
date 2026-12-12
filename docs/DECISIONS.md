# Architecture and Engineering Decisions — DocuPilot

This document records resolved architectural choices, explicit trade-offs, and items requiring verification at implementation or deployment time.

## 1. Resolved Baseline Decisions

### ADR-001: Single-Origin Modular Monolith (FastAPI + React)
- **Decision:** Run a single FastAPI backend that serves `/api/*` endpoints and, in production, the built React static assets from the same origin.
- **Rationale:** Simplifies CORS, cookie authentication, free-tier hosting (one Render Free web service), and deployment without adding paid frontend hosting or microservices.

### ADR-002: Browser IndexedDB Persistence + Stateless Server
- **Decision:** Store original uploaded documents, revisions, edit plans, QA reports, and history in browser IndexedDB (`frontend`), keeping the backend stateless between requests using short-lived temporary directories.
- **Rationale:** Render Free provides an ephemeral filesystem with no free persistent disks and limited 512 MB RAM. Avoiding server-side SQLite persistence ensures the app keeps working seamlessly after service restarts or spin-downs.
- **User Trade-off:** Documents are local to the user's browser/device and do not sync automatically across devices. A "Delete All Data" control and clear UI notice must disclose this.

### ADR-003: AI Plans; Deterministic Python Executes
- **Decision:** Gemini (`google-genai` SDK) only interprets prompts and emits a strict Pydantic-validated structured edit plan. Deterministic Python services (`python-docx`, PyMuPDF) apply approved operations to a copy of the document.
- **Rationale:** Prevents binary corruption, hallucinated rewrites of untouched sections, and arbitrary code execution. Preserves academic integrity.

### ADR-004: Browser-Side Previews (`PDF.js` and `docx-preview`) + Actual Export Rendering
- **Decision:** Preview PDFs with `PDF.js` and DOCX files with `docx-preview` in the browser, while LibreOffice headless generates real PDF exports from DOCX revisions on the backend.
- **Rationale:** Gives instant client-side previewing of uploaded/revised DOCX and PDF files without overloading the 512 MB Render Free server for every scroll/zoom, while still producing real LibreOffice-converted PDFs for download and verification.

### ADR-005: Shared-Password Session Gate for Single-User MVP
- **Decision:** Protect the application with `APP_ACCESS_PASSWORD` and HMAC-signed HttpOnly session cookies (`SESSION_SECRET`) plus login rate limiting. Production mode fails closed if either secret is missing.
- **Rationale:** Keeps the single-user MVP private without needing a database or external auth service, while keeping credentials strictly server-side.

### ADR-006: Configurable Gemini Flash Model (`google-genai`)
- **Decision:** Use the official `google-genai` Python SDK with a configurable `GEMINI_MODEL` environment variable (defaulting to a current Flash-tier model such as `gemini-4-hydrogen` per Google AI Studio documentation, overridable via env).
- **Rationale:** Avoids hardcoding deprecated models and allows instant model switching without code changes.

## 2. Unresolved / Deployment-Time Verification Items

1. **LibreOffice memory footprint on Render Free (512 MB RAM):**
   - Must be tested in Docker locally (`--headless --norestore --nofirststartwizard`) with strict concurrency (`MAX_CONCURRENT_CONVERSIONS=1`) and timeout (`CONVERSION_TIMEOUT_SECONDS=60`). If LibreOffice exceeds 512 MB on large files, document the page/size ceiling or graceful fallback.
2. **PDF-to-DOCX conversion (`pdf2docx`):**
   - Layout fidelity varies widely on academic PDFs with equations, multi-column layouts, or code blocks. Must be tested in Phase 5 against synthetic fixtures and gated behind explicit conversion warnings.
3. **OCR for scanned PDFs (Tesseract):**
   - Deferred beyond MVP unless Tesseract fits cleanly in the free-tier container footprint without degrading build/memory limits. Scanned PDFs are explicitly detected and reported clearly to the user.
4. **Render Free cold-start & no-card verification:**
   - Re-verify Render Free account/billing rules and cold-start behavior (~15-minute spin-down, ~1-minute wake-up) immediately during Phase 9 deployment.
