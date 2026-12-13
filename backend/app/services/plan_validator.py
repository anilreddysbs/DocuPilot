"""Deterministic validation, deduplication, and conflict detection for AI edit plans."""

from __future__ import annotations

import uuid

from app.schemas.document import DocumentAnalysis, TextBlock
from app.schemas.plan import (
    EditOperation,
    EditPlan,
    GeminiPlanDraft,
    UnsupportedOperationNote,
)

MAX_OPERATIONS_PER_PLAN = 25

DOCX_ONLY_OPERATIONS = {
    "rewrite_paragraph",
    "fix_grammar_spelling",
    "format_heading",
    "format_text",
    "format_paragraph",
    "set_page_margins",
    "edit_header_footer",
    "edit_table_cell",
}

PDF_ONLY_OPERATIONS = {
    "pdf_remove_pages",
    "pdf_reorder_pages",
    "convert_pdf_to_docx",
}


def _block_matches_scope(block: TextBlock, op: EditOperation) -> bool:
    if op.protect_code_and_outputs and block.is_protected:
        return False
    if op.target_block_id and block.block_id != op.target_block_id:
        return False
    if op.page_number is not None and block.page_number != op.page_number:
        return False

    scope = op.target_scope
    if scope == "headings":
        return block.kind == "heading"
    if scope == "tables":
        return block.kind == "table_cell"
    if scope == "headers":
        return block.kind == "header"
    if scope == "footers":
        return block.kind == "footer"
    if scope == "body":
        return block.kind in {"paragraph", "heading", "pdf_block"}
    return True


def _count_matches_in_analysis(analysis: DocumentAnalysis, op: EditOperation) -> int:
    if not op.old_text:
        if op.target_block_id:
            return sum(1 for b in analysis.blocks if b.block_id == op.target_block_id)
        if op.target_scope == "headings":
            return len(analysis.headings)
        return op.expected_matches
    needle = op.old_text
    count = 0
    for block in analysis.blocks:
        if _block_matches_scope(block, op):
            count += block.text.count(needle)
    return count


def validate_and_enrich_plan(
    draft: GeminiPlanDraft,
    analysis: DocumentAnalysis,
    model_used: str,
) -> EditPlan:
    """Validate draft operations against document format, blocks, duplicates, and conflicts."""
    if len(draft.operations) > MAX_OPERATIONS_PER_PLAN:
        raise ValueError(f"Plan contains too many operations (max {MAX_OPERATIONS_PER_PLAN}).")

    valid_block_ids = {b.block_id for b in analysis.blocks}
    protected_block_ids = {b.block_id for b in analysis.blocks if b.is_protected}
    unsupported = list(draft.unsupported_operations)
    warnings = list(draft.warnings)
    conflicts: list[str] = []
    accepted: list[EditOperation] = []
    seen_signatures: set[tuple[str, str, str | None, str | None, str | None]] = set()
    replace_targets: dict[str, set[str]] = {}

    if analysis.is_scanned and not analysis.is_searchable:
        warnings.append(
            "This PDF is scanned/image-only. Direct text edits are not supported without OCR."
        )

    for idx, raw_op in enumerate(draft.operations):
        op = raw_op.model_copy(deep=True)
        if not op.operation_id:
            op.operation_id = f"op-{idx + 1}"

        # Format compatibility guard
        if analysis.format == "pdf" and op.operation_type in DOCX_ONLY_OPERATIONS:
            unsupported.append(
                UnsupportedOperationNote(
                    requested_action=op.description,
                    reason=(
                        f"'{op.operation_type}' requires a DOCX document. "
                        "Convert the PDF to DOCX first if full reflow editing is acceptable."
                    ),
                )
            )
            continue

        if analysis.format == "docx" and op.operation_type in PDF_ONLY_OPERATIONS:
            unsupported.append(
                UnsupportedOperationNote(
                    requested_action=op.description,
                    reason=f"'{op.operation_type}' applies only to PDF documents.",
                )
            )
            continue

        if analysis.format == "pdf" and analysis.is_scanned and not analysis.is_searchable:
            if op.operation_type == "replace_text":
                unsupported.append(
                    UnsupportedOperationNote(
                        requested_action=op.description,
                        reason="Cannot replace text in a scanned image-only PDF without OCR.",
                    )
                )
                continue

        # Target block verification
        if op.target_block_id and op.target_block_id not in valid_block_ids:
            op.ambiguous = True
            op.risks.append(
                f"Target block '{op.target_block_id}' was not found; verify before applying."
            )

        if op.target_block_id and op.target_block_id in protected_block_ids:
            op.ambiguous = True
            op.requires_confirmation = True
            op.risks.append(
                "Target block looks like program code or execution output (protected by default)."
            )

        # Deduplicate identical operations
        signature = (
            op.operation_type,
            op.target_scope,
            op.target_block_id,
            op.old_text,
            op.new_text,
        )
        if signature in seen_signatures:
            continue
        seen_signatures.add(signature)

        # Detect replacement conflicts
        if op.operation_type == "replace_text" and op.old_text:
            new_val = op.new_text or ""
            prev_targets = replace_targets.setdefault(op.old_text, set())
            if prev_targets and new_val not in prev_targets:
                conflicts.append(
                    f"Conflicting replacements for '{op.old_text[:40]}': "
                    f"proposed values differ."
                )
                op.ambiguous = True
            prev_targets.add(new_val)

            computed_matches = _count_matches_in_analysis(analysis, op)
            op.expected_matches = computed_matches
            if computed_matches == 0:
                op.ambiguous = True
                op.risks.append(
                    "No exact matches found in unprotected blocks; review text casing/punctuation."
                )
            elif analysis.format == "pdf" and len(new_val) > len(op.old_text) + 12:
                op.risks.append(
                    "Replacement text is significantly longer than original PDF text; "
                    "PDF bounding-box safety check may reject overflow."
                )

        if op.operation_type == "pdf_remove_pages" and op.page_numbers:
            invalid_pages = [p for p in op.page_numbers if p < 1 or p > analysis.page_count]
            if invalid_pages:
                op.ambiguous = True
                op.risks.append(f"Requested page numbers out of range: {invalid_pages}")

        accepted.append(op)

    return EditPlan(
        plan_id=uuid.uuid4().hex,
        document_id=analysis.document_id,
        document_format=analysis.format,
        source_sha256=analysis.sha256,
        summary=draft.summary,
        operations=accepted,
        unsupported_operations=unsupported,
        conflicts=conflicts,
        clarification_questions=draft.clarification_questions,
        protected_sections_note=draft.protected_sections_note,
        warnings=warnings,
        model_used=model_used,
        requires_approval=True,
    )
