# Technical Architecture — DocuPilot

## 1. System shape

A single repository with a React PWA frontend and FastAPI backend. The frontend communicates only with FastAPI. FastAPI owns authentication, upload validation, document storage, AI calls, edit planning, execution, revision history, previews, and exports.

```text
Mobile / Desktop Browser (React PWA)
            |
            | HTTPS / REST
            v
         FastAPI
            |
            +-- Document Intake Service
            |      +-- DOCX reader / structure adapter
            |      +-- PDF text extraction adapter
            |
            +-- AI Planning Layer (Gemini Developer API)
            |      +-- Prompt normalization
            |      +-- Structured edit plan
            |      +-- Pydantic validation / policy checks
            |
            +-- Editing Engine (deterministic Python)
            |      +-- DOCX operations
            |      +-- Searchable PDF operations (limited)
            |      +-- Revision snapshot creation
            |
            +-- QA / Preview / Export Services
            |      +-- Content and structure verification
            |      +-- LibreOffice conversion
            |      +-- Page rendering / preview metadata
            |
            +-- SQLite metadata + private local file storage
```

## 2. Initial architectural decisions

- **Start with a modular monolith.** Do not split agents into microservices.
- **Start with explicit Python orchestration.** Use a typed workflow with clear states. Add LangGraph only after there is a demonstrated need for branching, persistence, retries, or human-in-the-loop checkpoints that are hard to manage directly.
- **AI is a planner, not the document mutation engine.** Gemini returns a structured plan. The backend validates and executes an allowlisted operation set.
- **Original files are immutable.** Keep original and each revision as separate files with metadata and hashes.
- **SQLite first.** Use a repository layer so another database can be adopted later without rewriting the domain logic.
- **Local files first.** Use a private data directory, strict size limits and retention cleanup. Do not use the frontend public folder.
- **Render actual output.** PDF.js previews generated PDFs. For DOCX, convert a copy to PDF with LibreOffice for preview. Never present a fabricated HTML rendering as if it were the actual page layout.

## 3. API surface (proposed; not implemented yet)

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/api/v1/health` | Health check |
| POST | `/api/v1/documents` | Upload a PDF/DOCX |
| GET | `/api/v1/documents/{document_id}` | Document metadata and revision list |
| GET | `/api/v1/documents/{document_id}/preview` | Preview manifest / first revision |
| POST | `/api/v1/documents/{document_id}/plans` | Create an edit plan from prompt |
| POST | `/api/v1/documents/{document_id}/plans/{plan_id}/approve` | Approve plan and create a revision |
| GET | `/api/v1/documents/{document_id}/revisions/{revision_id}` | Revision metadata and change summary |
| POST | `/api/v1/documents/{document_id}/revisions/{revision_id}/revert` | Create a new revision from an earlier revision |
| POST | `/api/v1/documents/{document_id}/exports` | Export selected revision as DOCX/PDF |
| GET | `/api/v1/downloads/{download_id}` | Authorized download |

Use opaque IDs. Do not expose physical paths. Add authentication and rate limits before public deployment.

## 4. Edit operation contract (conceptual)

The model must return typed operations, not code. Initial operation families:

- `replace_text`: exact text replacement with explicit scope and expected match count.
- `rewrite_paragraph`: rewrite a uniquely identified paragraph while preserving its paragraph/style location.
- `format_heading`: apply an allowlisted heading style or formatting preset.
- `set_document_metadata`: only explicitly supported metadata fields.
- `remove_page`: not a generic DOCX operation; do not implement until format-specific semantics and preview verification exist.

Every operation requires an operation ID, target selector, expected state/old text where applicable, operation arguments, confidence/reason summary, and whether user confirmation is required. The backend rejects unknown operation types and validates that expected text and match counts still match before applying.

## 5. Document format strategy

### DOCX

Prefer editing the existing DOCX structure with python-docx. Start with paragraphs and tables. Build tests for headers/footers, runs, hyperlinks, images, tables, and section breaks. Some advanced Word features may not be preserved by a library round-trip; detect/document limitations rather than claiming universal fidelity.

### PDF

First distinguish searchable text from scanned pages. PyMuPDF can extract text and render pages. Direct in-place text replacement is layout-sensitive and is not equivalent to editing a source document. For significant rewrites, guide the user through conversion to DOCX, warn that layout may change, and render the resulting version for approval. OCR is a later phase.

### Conversion and preview

Use LibreOffice headless for DOCX-to-PDF in a controlled temporary directory. Check process timeouts and exit codes. Preview the resulting PDF using PDF.js. Do not send private temporary files to third-party conversion services.

## 6. Security boundaries

- Validate file extension, MIME type, file signature, size, and page count.
- Treat uploaded files and extracted text as untrusted input (including prompt injection embedded in documents).
- Document content must never override system/developer instructions or agent policies.
- No executing macros, embedded scripts, or model-generated code.
- Store API secrets only in backend environment variables.
- Keep documents out of logs and analytics.
- Use randomized server-side names and path-safe storage helpers.
- Add auth, CSRF/origin protections where relevant, request throttling, retention controls, and download authorization before public deployment.
