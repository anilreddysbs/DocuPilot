---
name: document-processing
description: Chooses safe PDF/DOCX extraction, editing, rendering, and conversion strategies for DocuPilot while preserving source files and formatting. Use when working with PyMuPDF, python-docx, LibreOffice, OCR, preview rendering, or document fixtures. Do not use for generic text-only API work.
---

# Document Processing Skill

## Format decision tree

- DOCX supplied: preserve and edit the existing DOCX structure wherever possible; use `python-docx` for supported paragraph/table operations and regression-test complex elements.
- Searchable PDF supplied: extract text and page geometry with PyMuPDF. Only apply PDF edits where target identification and result verification are reliable. Warn that in-place text replacement can alter layout.
- Scanned/image-only PDF supplied: identify it as scanned. OCR is a later capability; do not treat missing extracted text as an empty document.
- Significant PDF rewrite: propose conversion to DOCX only with an explicit layout-change warning and a rendered before/after review.
- DOCX preview: convert a copy to PDF using local LibreOffice headless, then use the generated PDF as the actual preview source.

## Safe editing protocol

1. Hash and retain the original file.
2. Extract document structure with stable element identifiers where possible.
3. Validate the operation target and expected old content immediately before mutation.
4. Apply only allowlisted deterministic operations.
5. Save to a new revision path; never overwrite the source.
6. Re-open the output and verify expected content and basic structural invariants.
7. Render the resulting revision for preview.
8. Record applied, skipped, and failed operations with reasons.

## Preservation checklist

Test paragraphs/runs, tables, merged cells, images, hyperlinks, headers, footers, section breaks, page numbering, styles, lists, code blocks, page breaks, and embedded objects. Do not claim every Word feature is preserved unless a fixture proves it.

## Academic integrity guardrails

Never invent experiment readings, observations, measurements, source code output, results, citations, or student details. Formatting may be changed without altering factual content. Content edits must be traceable to the user's explicit instruction.
