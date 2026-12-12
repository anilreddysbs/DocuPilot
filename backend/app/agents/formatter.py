"""Formatting Agent: applies allowlisted DOCX style, font, alignment, spacing, and margin edits."""

from __future__ import annotations

from docx.document import Document as DocxDocument

from app.schemas.execution import OperationOutcome
from app.schemas.plan import EditOperation
from app.services.docx_editor import (
    apply_formatting_to_paragraph,
    apply_margins_to_document,
    iter_target_paragraphs,
)

FORMATTING_OPERATION_TYPES = {
    "format_heading",
    "format_text",
    "format_paragraph",
    "set_page_margins",
}


class FormattingAgent:
    """Applies allowlisted formatting operations while preserving existing structure."""

    def apply_operations(
        self,
        doc: DocxDocument,
        operations: list[EditOperation],
    ) -> list[OperationOutcome]:
        outcomes: list[OperationOutcome] = []
        for op in operations:
            if op.operation_type not in FORMATTING_OPERATION_TYPES:
                continue
            outcomes.append(self._apply_single(doc, op))
        return outcomes

    def _apply_single(self, doc: DocxDocument, op: EditOperation) -> OperationOutcome:
        if op.operation_type == "set_page_margins":
            if not op.page_margins:
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="failed",
                    message="set_page_margins requires margin values.",
                )
            sections_updated = apply_margins_to_document(doc, op.page_margins)
            return OperationOutcome(
                operation_id=op.operation_id,
                operation_type=op.operation_type,
                status="applied" if sections_updated else "skipped",
                changes_count=sections_updated,
                message=f"Updated page margins on {sections_updated} section(s).",
            )

        if not op.formatting:
            return OperationOutcome(
                operation_id=op.operation_id,
                operation_type=op.operation_type,
                status="failed",
                message=f"{op.operation_type} requires formatting options.",
            )

        effective_op = op
        if op.operation_type == "format_heading" and not op.target_block_id:
            effective_op = op.model_copy(update={"target_scope": "headings"})

        targets = iter_target_paragraphs(doc, effective_op)
        # If heading scope had no Heading styles, allow matching paragraphs containing old_text
        if not targets and op.old_text:
            fallback_op = op.model_copy(update={"target_scope": "body"})
            targets = [
                p for p in iter_target_paragraphs(doc, fallback_op) if op.old_text in p.text
            ]

        updated = 0
        for para in targets:
            if op.old_text and op.old_text not in para.text:
                continue
            if apply_formatting_to_paragraph(para, op.formatting, doc=doc):
                updated += 1

        if updated == 0:
            return OperationOutcome(
                operation_id=op.operation_id,
                operation_type=op.operation_type,
                status="skipped",
                message="No matching paragraphs found to format.",
            )

        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="applied",
            changes_count=updated,
            message=f"Applied formatting to {updated} paragraph(s).",
        )
