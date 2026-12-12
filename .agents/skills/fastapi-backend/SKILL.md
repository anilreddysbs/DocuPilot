---
name: fastapi-backend
description: Designs and implements DocuPilot backend APIs with FastAPI, Pydantic, typed service boundaries, upload validation, error handling, and testable dependency injection. Use when creating or changing backend routes, schemas, services, or configuration. Do not use for React UI or document-format algorithms in isolation.
---

# FastAPI Backend Skill

## Backend conventions

- Keep the FastAPI app in `backend/app`; expose an application factory if it improves test isolation.
- Use versioned routes under `/api/v1`.
- Keep route handlers thin: parse/validate request, call a service, map domain errors to HTTP responses.
- Define request/response models with Pydantic. Keep internal domain models separate when useful.
- Read configuration from environment variables through one settings module. Never read secrets in the frontend.
- Inject services/clients so tests can replace Gemini, storage, conversion, and databases with fakes.
- Use async only for non-blocking I/O. Run CPU-bound or blocking conversion/document libraries outside the event loop (thread/process worker as appropriate).
- Return opaque IDs, never host filesystem paths.
- Add request size limits, timeouts, and clear error codes.

## Upload security checklist

1. Enforce extension allowlist (`.docx`, `.pdf` for the MVP).
2. Enforce maximum upload bytes before reading full content into memory.
3. Check MIME type and file signature; do not trust the browser-provided content type alone.
4. Use randomized server filenames and path-safe storage.
5. Store outside public/static directories.
6. Bound PDF page count and conversion runtime.
7. Do not execute macros, embedded scripts, or document-supplied code.
8. Add cleanup and retention metadata.

## Testing

- Use pytest and FastAPI TestClient/httpx.
- Test valid input, invalid extension, oversize files, malformed payloads, service failure, and access control.
- Mock external Gemini calls in unit tests; CI must not require a real API key.
- Assert response shape and resulting file behavior, not just status codes.
