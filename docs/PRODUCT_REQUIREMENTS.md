# Product Requirements — DocuPilot

## Problem

Students repeatedly receive lab manuals, records, assignments, and reports that require small edits. Editing each occurrence manually is repetitive, especially on a phone. Existing generic chat tools can rewrite content but often do not preserve the source document's layout or produce a verifiable edited file.

## Primary user

A B.Tech student who needs to make frequent, relatively small changes to lab manuals and academic documents, often from a mobile device.

## Core user journey

1. Open DocuPilot on phone or desktop.
2. Upload a DOCX or PDF document.
3. See file details and a rendered preview.
4. Enter one or more instructions in natural language.
5. Review the AI-generated edit plan, including scope and occurrence counts where available.
6. Approve, edit, or reject the plan.
7. Apply operations to a new revision.
8. Inspect changed pages and a change summary.
9. Undo by reverting to an earlier revision or submit another prompt.
10. Export as DOCX or PDF when supported.

## MVP capabilities

- DOCX upload, reading, deterministic text replacement, limited paragraph rewrite, and basic formatting operations.
- Searchable PDF upload, text extraction, preview, and carefully scoped replacement where safe.
- Multi-instruction prompt planning.
- Structured approval screen before document mutation.
- Immutable original plus numbered revisions.
- Original/updated preview and change summary.
- DOCX and PDF export where conversion is supported.
- Mobile-first responsive UI and PWA installation.
- Single-user access for the first private MVP.

## Not in the first MVP

- Full fidelity editing of arbitrary scanned PDFs.
- Guaranteed page-identical PDF-to-DOCX conversion.
- Complex edits to SmartArt, charts, embedded objects, or every Word feature.
- Public multi-tenant collaboration, teams, billing, or document sharing.
- Bulk folders, cloud drives, email integrations, or native mobile apps.

## Safety and correctness

- Do not change academic facts, code results, measured values, or experiment observations unless the user supplies the intended replacement.
- Show ambiguous/multiple-match cases for confirmation.
- Never silently apply an operation whose target cannot be identified confidently.
- Report skipped or partially completed operations.
- Make the original downloadable and keep rollback available.
- Warn when PDF layout may shift or scanned text is uncertain.

## Success criteria for first end-to-end demo

Given a test DOCX lab manual with repeated sample college/student placeholders, a user can request replacements and heading formatting, review the plan, approve it, view an updated rendered preview, revert to the original revision, and download both DOCX and PDF. Automated tests confirm the original is unchanged and the output contains the expected modifications.
