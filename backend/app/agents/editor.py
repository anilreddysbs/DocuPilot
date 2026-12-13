"""Content Editing Agent: executes approved deterministic content operations on DOCX."""

from __future__ import annotations

from docx.document import Document as DocxDocument

from app.schemas.execution import OperationOutcome
from app.schemas.plan import EditOperation
from app.services.docx_editor import (
    is_paragraph_protected,
    iter_target_paragraphs,
    replace_text_preserving_runs,
    set_paragraph_text_preserving_style,
)

CONTENT_OPERATION_TYPES = {
    "replace_text",
    "rewrite_paragraph",
    "fix_grammar_spelling",
    "edit_header_footer",
    "edit_table_cell",
}


class ContentEditingAgent:
    """Applies allowlisted content mutations to a mutable DOCX Document copy."""

    def apply_operations(
        self,
        doc: DocxDocument,
        operations: list[EditOperation],
    ) -> list[OperationOutcome]:
        outcomes: list[OperationOutcome] = []
        for op in operations:
            if op.operation_type not in CONTENT_OPERATION_TYPES:
                continue
            outcomes.append(self._apply_single(doc, op))
        return outcomes

    def _apply_single(self, doc: DocxDocument, op: EditOperation) -> OperationOutcome:
        if op.operation_type == "replace_text":
            if not op.old_text or op.new_text is None:
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="failed",
                    message="replace_text requires both old_text and new_text.",
                )
            total_replaced = 0
            for para in iter_target_paragraphs(doc, op):
                total_replaced += replace_text_preserving_runs(para, op.old_text, op.new_text)
            if total_replaced == 0:
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="skipped",
                    message=f"No unprotected matches found for '{op.old_text[:50]}'.",
                )
            return OperationOutcome(
                operation_id=op.operation_id,
                operation_type=op.operation_type,
                status="applied",
                changes_count=total_replaced,
                message=f"Replaced {total_replaced} occurrence(s) while preserving run formatting.",
            )

        if op.operation_type in {"rewrite_paragraph", "fix_grammar_spelling"}:
            if op.new_text is None:
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="failed",
                    message=f"{op.operation_type} requires new_text.",
                )
            # If old_text is supplied, perform targeted run-preserving replacement first
            if op.old_text:
                total = 0
                for para in iter_target_paragraphs(doc, op):
                    total += replace_text_preserving_runs(para, op.old_text, op.new_text)
                if total > 0:
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="applied",
                        changes_count=total,
                        message=f"Updated {total} matching text segment(s).",
                    )
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="skipped",
                    message="Expected original text was not found in unprotected blocks.",
                )

            if op.target_block_id:
                paras = iter_target_paragraphs(doc, op)
                if not paras:
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="failed",
                        message=f"Target block '{op.target_block_id}' not found.",
                    )
                set_paragraph_text_preserving_style(paras[0], op.new_text)
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="applied",
                    changes_count=1,
                    message=f"Updated paragraph '{op.target_block_id}'.",
                )

            return OperationOutcome(
                operation_id=op.operation_id,
                operation_type=op.operation_type,
                status="skipped",
                message="Skipped: requires either old_text or target_block_id for safe edit.",
            )

        if op.operation_type == "edit_header_footer":
            scope = op.target_scope if op.target_scope in {"headers", "footers"} else "headers"
            scoped_op = op.model_copy(update={"target_scope": scope})
            paras = iter_target_paragraphs(doc, scoped_op)
            if op.old_text and op.new_text is not None:
                total = sum(
                    replace_text_preserving_runs(p, op.old_text, op.new_text) for p in paras
                )
                if total == 0:
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="skipped",
                        message="No matching header/footer text found.",
                    )
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="applied",
                    changes_count=total,
                    message=f"Updated {total} header/footer occurrence(s).",
                )
            if op.new_text is not None:
                updated = 0
                if op.target_block_id:
                    if paras:
                        set_paragraph_text_preserving_style(paras[0], op.new_text)
                        updated = 1
                else:
                    for section in doc.sections:
                        container = section.header if scope == "headers" else section.footer
                        container_paragraphs = list(container.paragraphs)
                        if not container_paragraphs:
                            continue
                        if op.protect_code_and_outputs and any(
                            is_paragraph_protected(p) for p in container_paragraphs
                        ):
                            continue
                        set_paragraph_text_preserving_style(
                            container_paragraphs[0], op.new_text
                        )
                        for extra in container_paragraphs[1:]:
                            set_paragraph_text_preserving_style(extra, "")
                        updated += 1
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="applied" if updated else "skipped",
                    changes_count=updated,
                    message=(
                        f"Updated {scope} in {updated} section(s) without leaving "
                        "stale header/footer paragraphs."
                    ),
                )

        if op.operation_type == "edit_table_cell":
            if op.new_text is None:
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="failed",
                    message="edit_table_cell requires new_text.",
                )
            if (
                op.table_index is not None
                and op.row_index is not None
                and op.col_index is not None
            ):
                if op.table_index >= len(doc.tables):
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="failed",
                        message=f"Table index {op.table_index} out of range.",
                    )
                table = doc.tables[op.table_index]
                row_invalid = op.row_index >= len(table.rows)
                if row_invalid or op.col_index >= len(table.rows[op.row_index].cells):
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="failed",
                        message="Table row or column index out of range.",
                    )
                cell = table.rows[op.row_index].cells[op.col_index]
                if op.protect_code_and_outputs and any(
                    is_paragraph_protected(p) for p in cell.paragraphs
                ):
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="skipped",
                        message="Target table cell is protected as code or program output.",
                    )
                if op.old_text:
                    total = sum(
                        replace_text_preserving_runs(p, op.old_text, op.new_text)
                        for p in cell.paragraphs
                    )
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="applied" if total else "skipped",
                        changes_count=total,
                        message=f"Replaced {total} match(es) in table cell.",
                    )
                if cell.paragraphs:
                    set_paragraph_text_preserving_style(cell.paragraphs[0], op.new_text)
                    for extra in cell.paragraphs[1:]:
                        set_paragraph_text_preserving_style(extra, "")
                else:
                    cell.text = op.new_text
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="applied",
                    changes_count=1,
                    message="Updated table cell content.",
                )

            # Fallback to table-scoped text replacement
            if op.old_text:
                scoped = op.model_copy(update={"target_scope": "tables"})
                total = sum(
                    replace_text_preserving_runs(p, op.old_text, op.new_text)
                    for p in iter_target_paragraphs(doc, scoped)
                )
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="applied" if total else "skipped",
                    changes_count=total,
                    message=f"Updated {total} table cell occurrence(s).",
                )

        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="skipped",
            message="Insufficient target details for content operation.",
        )
