"""Document QA Agent: verifies edited files, protected sections, readability, and diffs."""

from __future__ import annotations

import hashlib
import io
from collections import Counter

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH

from app.agents.reader import DocumentReaderAgent
from app.schemas.document import DocumentAnalysis, DocumentFormat
from app.schemas.execution import DiffChangeItem, OperationOutcome, QAReport
from app.schemas.plan import EditOperation
from app.services.docx_editor import iter_target_paragraphs


def _blocks_in_operation_scope(
    analysis: DocumentAnalysis,
    operation: EditOperation,
    ignore_page_number: bool = False,
) -> list:
    """Return extracted blocks that the operation was allowed to change."""
    blocks = analysis.blocks
    if operation.target_block_id and analysis.format in {"docx", "pdf"}:
        blocks = [b for b in blocks if b.block_id == operation.target_block_id]
    elif operation.table_index is not None:
        expected_id = (
            f"doc-t-{operation.table_index}-r-{operation.row_index}-c-{operation.col_index}"
        )
        blocks = [b for b in blocks if b.block_id == expected_id]
    else:
        if operation.page_number is not None and not ignore_page_number:
            blocks = [b for b in blocks if b.page_number == operation.page_number]
        if operation.target_scope == "headings":
            blocks = [b for b in blocks if b.kind == "heading"]
        elif operation.target_scope == "tables":
            blocks = [b for b in blocks if b.kind == "table_cell"]
        elif operation.target_scope == "headers":
            blocks = [b for b in blocks if b.kind == "header"]
        elif operation.target_scope == "footers":
            blocks = [b for b in blocks if b.kind == "footer"]
        elif operation.target_scope == "body":
            blocks = [
                b for b in blocks
                if b.kind in {"paragraph", "heading", "pdf_block"}
            ]
    if operation.protect_code_and_outputs:
        blocks = [b for b in blocks if not b.is_protected]
    return blocks


def _verify_docx_formatting(
    revised_bytes: bytes,
    operations: list[EditOperation],
    outcomes: list[OperationOutcome],
) -> list[str]:
    """Independently verify requested DOCX formatting after reopening the output."""
    errors: list[str] = []
    outcome_map = {item.operation_id: item for item in outcomes}
    try:
        doc = Document(io.BytesIO(revised_bytes))
    except Exception as exc:
        return [f"Formatting verification could not reopen DOCX: {type(exc).__name__}."]

    alignment_map = {
        "left": WD_ALIGN_PARAGRAPH.LEFT,
        "center": WD_ALIGN_PARAGRAPH.CENTER,
        "right": WD_ALIGN_PARAGRAPH.RIGHT,
        "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
    }
    for operation in operations:
        outcome = outcome_map.get(operation.operation_id)
        if not outcome or outcome.status != "applied":
            continue
        if operation.operation_type == "set_page_margins" and operation.page_margins:
            margins = operation.page_margins
            for section_index, section in enumerate(doc.sections):
                for field, expected in (
                    ("top_margin", margins.top_in),
                    ("bottom_margin", margins.bottom_in),
                    ("left_margin", margins.left_in),
                    ("right_margin", margins.right_in),
                ):
                    if expected is None:
                        continue
                    actual = getattr(section, field)
                    if actual is None or abs(actual.inches - expected) > 0.02:
                        errors.append(
                            f"Formatting verification failed for {field} in section "
                            f"{section_index + 1}."
                        )
            continue

        if operation.operation_type not in {
            "format_heading", "format_text", "format_paragraph"
        } or not operation.formatting:
            continue

        effective = operation
        if operation.operation_type == "format_heading" and not operation.target_block_id:
            effective = operation.model_copy(update={"target_scope": "headings"})
        targets = iter_target_paragraphs(doc, effective)
        if not targets and operation.old_text:
            fallback = operation.model_copy(update={"target_scope": "body"})
            targets = [
                paragraph for paragraph in iter_target_paragraphs(doc, fallback)
                if operation.old_text in paragraph.text
            ]
        elif operation.old_text:
            targets = [p for p in targets if operation.old_text in p.text]

        if not targets:
            errors.append(
                f"Formatting verification failed: target for '{operation.operation_id}' "
                "was not found."
            )
            continue

        formatting = operation.formatting
        for paragraph in targets:
            checks = (
                (formatting.bold, lambda run: run.bold, "bold"),
                (formatting.italic, lambda run: run.italic, "italic"),
                (formatting.underline, lambda run: run.underline, "underline"),
            )
            for expected, getter, label in checks:
                if expected is not None and any(
                    getter(run) is not expected for run in paragraph.runs
                ):
                    errors.append(
                        f"Formatting verification failed for {label} in "
                        f"'{operation.operation_id}'."
                    )
            if formatting.font_name is not None and any(
                run.font.name != formatting.font_name for run in paragraph.runs
            ):
                errors.append(
                    f"Formatting verification failed for font name in '{operation.operation_id}'."
                )
            if formatting.font_size_pt is not None and any(
                run.font.size is None
                or abs(run.font.size.pt - formatting.font_size_pt) > 0.2
                for run in paragraph.runs
            ):
                errors.append(
                    f"Formatting verification failed for font size in '{operation.operation_id}'."
                )
            if formatting.alignment is not None and paragraph.alignment != alignment_map[
                formatting.alignment
            ]:
                errors.append(
                    f"Formatting verification failed for alignment in '{operation.operation_id}'."
                )
            for field, expected in (
                ("space_before", formatting.space_before_pt),
                ("space_after", formatting.space_after_pt),
            ):
                if expected is not None:
                    actual = getattr(paragraph.paragraph_format, field)
                    if actual is None or abs(actual.pt - expected) > 0.2:
                        errors.append(
                            f"Formatting verification failed for {field} "
                            f"in '{operation.operation_id}'."
                        )
            if formatting.line_spacing is not None:
                actual_spacing = paragraph.paragraph_format.line_spacing
                if not isinstance(actual_spacing, (int, float)) or abs(
                    actual_spacing - formatting.line_spacing
                ) > 0.02:
                    errors.append(
                        f"Formatting verification failed for line spacing "
                        f"in '{operation.operation_id}'."
                    )
            if formatting.heading_level is not None:
                expected_style = f"Heading {formatting.heading_level}"
                if paragraph.style.name != expected_style:
                    errors.append(
                        f"Formatting verification failed for heading level "
                        f"in '{operation.operation_id}'."
                    )
    return errors


class DocumentQAAgent:
    """Validates edited output by reopening it and comparing against the original."""

    def __init__(self, reader: DocumentReaderAgent | None = None) -> None:
        self._reader = reader or DocumentReaderAgent()

    def verify(
        self,
        original_bytes: bytes,
        revised_bytes: bytes,
        filename: str,
        fmt: DocumentFormat,
        max_pages: int,
        approved_operations: list[EditOperation],
        outcomes: list[OperationOutcome],
        original_analysis: DocumentAnalysis | None = None,
    ) -> tuple[QAReport, DocumentAnalysis, list[DiffChangeItem]]:
        orig_sha = hashlib.sha256(original_bytes).hexdigest()
        rev_sha = hashlib.sha256(revised_bytes).hexdigest()
        checks: list[str] = []
        warnings: list[str] = []
        errors: list[str] = []

        orig_analysis = original_analysis or self._reader.analyze_bytes(
            original_bytes, filename, fmt, max_pages
        )

        file_readable = True
        try:
            rev_analysis = self._reader.analyze_bytes(
                revised_bytes,
                filename,
                fmt,
                max_pages,
                document_id=orig_analysis.document_id,
            )
            checks.append(
                f"Re-opened {fmt.upper()} successfully ({rev_analysis.page_count} page(s))."
            )
        except Exception as exc:
            file_readable = False
            errors.append(f"Modified {fmt.upper()} failed integrity check: {exc}")
            rev_analysis = orig_analysis

        # Verify protected code/output blocks remained unchanged unless explicitly targeted
        explicitly_unprotected_ids = {
            op.target_block_id for op in approved_operations
            if op.target_block_id and not op.protect_code_and_outputs
        }
        orig_protected = {
            b.block_id: b.text for b in orig_analysis.blocks
            if b.is_protected and b.block_id not in explicitly_unprotected_ids
        }
        rev_by_id = {b.block_id: b.text for b in rev_analysis.blocks}
        protected_intact = True
        if fmt == "pdf":
            surviving_original_pages = list(range(1, orig_analysis.page_count + 1))
            for operation in approved_operations:
                if operation.operation_type == "pdf_remove_pages":
                    for page_number in sorted(set(operation.page_numbers or []), reverse=True):
                        if 1 <= page_number <= len(surviving_original_pages):
                            surviving_original_pages.pop(page_number - 1)
                elif operation.operation_type == "pdf_reorder_pages":
                    requested_order = operation.page_numbers or []
                    if sorted(requested_order) == list(
                        range(1, len(surviving_original_pages) + 1)
                    ):
                        surviving_original_pages = [
                            surviving_original_pages[index - 1]
                            for index in requested_order
                        ]

            if rev_analysis.page_count != len(surviving_original_pages):
                errors.append(
                    "PDF page count does not match the approved page removal/reorder operations."
                )
            expected_texts = Counter(
                block.text
                for block in orig_analysis.blocks
                if block.is_protected
                and block.block_id not in explicitly_unprotected_ids
                and block.page_number in surviving_original_pages
            )
            actual_texts = Counter(
                block.text for block in rev_analysis.blocks if block.is_protected
            )
            if expected_texts != actual_texts:
                protected_intact = False
                errors.append(
                    "Protected PDF code/output content changed or disappeared unexpectedly."
                )
        else:
            for bid, orig_text in orig_protected.items():
                if rev_by_id.get(bid) != orig_text:
                    protected_intact = False
                    errors.append(f"Protected code/output block '{bid}' changed unexpectedly.")
        if protected_intact and orig_protected:
            checks.append(
                f"Verified {len(orig_protected)} protected block(s) stayed unchanged."
            )

        # Verify text edits in their intended target/scope, not just somewhere in the file.
        outcome_map = {o.operation_id: o for o in outcomes}
        for op in approved_operations:
            outcome = outcome_map.get(op.operation_id)
            if not outcome or outcome.status != "applied":
                continue
            if op.operation_type not in {
                "replace_text",
                "rewrite_paragraph",
                "fix_grammar_spelling",
                "edit_table_cell",
                "edit_header_footer",
            }:
                continue

            page_operations_change_indices = fmt == "pdf" and any(
                item.operation_type in {"pdf_remove_pages", "pdf_reorder_pages"}
                for item in approved_operations
            )
            before_blocks = _blocks_in_operation_scope(
                orig_analysis, op, ignore_page_number=page_operations_change_indices
            )
            after_blocks = _blocks_in_operation_scope(
                rev_analysis, op, ignore_page_number=page_operations_change_indices
            )
            if fmt == "pdf" and op.target_block_id:
                source_target = next(
                    (
                        block
                        for block in orig_analysis.blocks
                        if block.block_id == op.target_block_id
                    ),
                    None,
                )
                if source_target and source_target.bbox and source_target.page_number:
                    page_order = list(range(1, orig_analysis.page_count + 1))
                    for page_op in approved_operations:
                        if page_op.operation_type == "pdf_remove_pages" and page_op.page_numbers:
                            removed = set(page_op.page_numbers)
                            page_order = [
                                original_page
                                for current_page, original_page in enumerate(page_order, start=1)
                                if current_page not in removed
                            ]
                        elif (
                            page_op.operation_type == "pdf_reorder_pages"
                            and page_op.page_numbers
                            and sorted(page_op.page_numbers) == list(range(1, len(page_order) + 1))
                        ):
                            page_order = [page_order[index - 1] for index in page_op.page_numbers]
                    if source_target.page_number in page_order:
                        revised_page_number = page_order.index(source_target.page_number) + 1
                        x0, y0, x1, y1 = source_target.bbox
                        after_blocks = [
                            block
                            for block in rev_analysis.blocks
                            if block.page_number == revised_page_number
                            and block.bbox
                            and block.bbox[0] <= x1 + 3
                            and block.bbox[2] >= x0 - 3
                            and block.bbox[1] <= y1 + 3
                            and block.bbox[3] >= y0 - 3
                        ]
                    else:
                        after_blocks = []
            before_text = "\n".join(block.text for block in before_blocks)
            after_text = "\n".join(block.text for block in after_blocks)

            target_block_id = op.target_block_id
            if (
                not target_block_id
                and op.table_index is not None
                and op.row_index is not None
                and op.col_index is not None
            ):
                target_block_id = (
                    f"doc-t-{op.table_index}-r-{op.row_index}-c-{op.col_index}"
                )
            if fmt == "docx" and target_block_id:
                target_text = rev_by_id.get(target_block_id, "")
                text_found = op.new_text is None or op.new_text in target_text
            else:
                text_found = op.new_text is None or op.new_text in after_text

            if op.new_text and not text_found:
                errors.append(
                    f"Verification failed: expected text from '{op.operation_id}' "
                    "was not found in its target."
                )
            if op.old_text:
                before_count = before_text.count(op.old_text)
                after_count = after_text.count(op.old_text)
                if before_count == 0 or after_count >= before_count:
                    errors.append(
                        f"Verification failed: original text for '{op.operation_id}' "
                        "was not removed from the intended target."
                    )

        if fmt == "docx" and file_readable:
            errors.extend(
                _verify_docx_formatting(revised_bytes, approved_operations, outcomes)
            )

        # Unintended deletion heuristic
        if (
            orig_analysis.total_words > 20
            and rev_analysis.total_words < int(orig_analysis.total_words * 0.5)
        ):
            warnings.append(
                "Word count dropped by more than 50%; inspect the diff before exporting."
            )

        diff_items = self._compute_diff(orig_analysis, rev_analysis)
        applied_count = sum(1 for o in outcomes if o.status == "applied")
        skipped_count = sum(1 for o in outcomes if o.status == "skipped")
        failed_count = sum(1 for o in outcomes if o.status == "failed")

        if applied_count > 0 and orig_sha == rev_sha:
            warnings.append("Document bytes remained identical after applied operations.")
        elif orig_sha != rev_sha:
            checks.append("Created new revision with distinct SHA-256 hash; original untouched.")

        if approved_operations and applied_count == 0 and failed_count == 0:
            errors.append(
                "No approved operation was successfully applied; "
                "refusing to create an empty revision."
            )
        passed = (
            file_readable
            and protected_intact
            and len(errors) == 0
            and failed_count == 0
            and applied_count > 0
        )

        report = QAReport(
            passed=passed,
            original_sha256=orig_sha,
            revised_sha256=rev_sha,
            file_readable=file_readable,
            protected_sections_intact=protected_intact,
            operations_applied=applied_count,
            operations_skipped=skipped_count,
            operations_failed=failed_count,
            checks=checks,
            warnings=warnings,
            errors=errors,
            operation_outcomes=outcomes,
        )
        return report, rev_analysis, diff_items

    def _compute_diff(
        self,
        orig: DocumentAnalysis,
        rev: DocumentAnalysis,
    ) -> list[DiffChangeItem]:
        orig_map = {b.block_id: b.text for b in orig.blocks}
        rev_map = {b.block_id: b.text for b in rev.blocks}
        diffs: list[DiffChangeItem] = []

        for bid, old_text in orig_map.items():
            if bid not in rev_map:
                diffs.append(
                    DiffChangeItem(
                        block_id=bid,
                        change_type="removed",
                        before_text=old_text,
                        detail="Block removed",
                    )
                )
            elif rev_map[bid] != old_text:
                diffs.append(
                    DiffChangeItem(
                        block_id=bid,
                        change_type="modified",
                        before_text=old_text,
                        after_text=rev_map[bid],
                        detail="Text updated",
                    )
                )

        for bid, new_text in rev_map.items():
            if bid not in orig_map:
                diffs.append(
                    DiffChangeItem(
                        block_id=bid,
                        change_type="added",
                        after_text=new_text,
                        detail="Block added",
                    )
                )

        return diffs[:100]
