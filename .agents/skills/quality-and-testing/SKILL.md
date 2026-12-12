---
name: quality-and-testing
description: Defines and runs DocuPilot's automated tests, regression checks, security checks, and phase acceptance verification. Use after implementing a feature or before declaring a phase complete. Do not use for writing product requirements alone.
---

# Quality and Testing Skill

## Required approach

1. Read the current phase acceptance criteria in `docs/DEVELOPMENT_PHASES.md`.
2. Inspect the diff and identify affected boundaries.
3. Add unit tests for business logic and integration tests for API workflows.
4. Use deterministic fixtures and mocked provider calls.
5. Run relevant formatters, linters, type checks, and tests.
6. Record exact command outputs and any skipped checks.

## Document regression tests

- Verify the original remains unchanged (hash comparison).
- Verify the requested output text/style change.
- Verify unrelated paragraphs and tables remain intact.
- Verify a failed operation does not create a successful revision.
- Verify preview/export uses the same revision file as the download.
- Test corrupt, encrypted, scanned, unsupported, and oversized input paths where applicable.

## Security checks

- Search for accidental secrets and committed `.env` files.
- Check upload validation, path traversal protections, access control, and safe download naming.
- Confirm document text and secrets are not logged.
- Confirm the frontend bundle contains no Gemini API key.

Do not report tests as passed unless they were actually run. Distinguish not-run from failed.
