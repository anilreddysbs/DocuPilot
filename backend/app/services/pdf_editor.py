"""Deterministic, bounding-box-checked PDF editing helpers using PyMuPDF."""

from __future__ import annotations

import re

import fitz

from app.agents.reader import _detect_protected_block
from app.schemas.execution import OperationOutcome
from app.schemas.plan import EditOperation


def _rect_intersects_protected_block(page: fitz.Page, rect: fitz.Rect) -> bool:
    for block in page.get_text("blocks"):
        if len(block) < 7 or block[6] != 0:
            continue
        b_rect = fitz.Rect(block[:4])
        if b_rect.intersects(rect):
            protected, _ = _detect_protected_block(str(block[4]))
            if protected:
                return True
    return False


def _estimate_font_size(page: fitz.Page, rect: fitz.Rect) -> float:
    text_dict = page.get_text("dict")
    for block in text_dict.get("blocks", []):
        for line in block.get("lines", []):
            for span in line.get("spans", []):
                s_rect = fitz.Rect(span["bbox"])
                if s_rect.intersects(rect):
                    size = float(span.get("size", 11.0))
                    if 6.0 <= size <= 48.0:
                        return size
    return max(8.0, min(14.0, rect.height * 0.78))


def apply_pdf_operations(
    pdf_bytes: bytes,
    operations: list[EditOperation],
) -> tuple[bytes, list[OperationOutcome]]:
    """Apply safe PDF replacements and page operations on a copy of the PDF bytes."""
    pdf = fitz.open(stream=pdf_bytes, filetype="pdf")
    outcomes: list[OperationOutcome] = []

    try:
        if pdf.is_encrypted:
            raise ValueError("Encrypted PDFs cannot be edited.")

        # Detect scanned PDF upfront
        total_chars = sum(
            len(pdf.load_page(i).get_text("text").strip()) for i in range(pdf.page_count)
        )
        # Resolve all text edits against the original page numbering and block IDs.
        # Page removal/reordering remains safe and supported for scanned PDFs.
        # before any remove/reorder operation changes the page sequence.
        ordered_operations = [
            op for op in operations if op.operation_type == "replace_text"
        ] + [op for op in operations if op.operation_type != "replace_text"]
        resolved_block_targets: dict[str, tuple[int, fitz.Rect]] = {}
        for op in ordered_operations:
            if op.operation_type != "replace_text" or not op.target_block_id:
                continue
            match = re.fullmatch(r"pdf-p(\\d+)-b(\\d+)", op.target_block_id)
            if not match:
                continue
            page_number, block_index = int(match.group(1)), int(match.group(2))
            if not 1 <= page_number <= pdf.page_count:
                continue
            source_page = pdf.load_page(page_number - 1)
            source_blocks = [
                block for block in source_page.get_text("blocks")
                if len(block) >= 7 and block[6] == 0 and str(block[4]).strip()
            ]
            if 0 <= block_index < len(source_blocks):
                resolved_block_targets[op.operation_id] = (
                    page_number - 1,
                    fitz.Rect(source_blocks[block_index][:4]),
                )
        for op in ordered_operations:
            if op.operation_type == "replace_text":
                if total_chars < 15:
                    outcomes.append(
                        OperationOutcome(
                            operation_id=op.operation_id,
                            operation_type=op.operation_type,
                            status="failed",
                            message=(
                                "Scanned/image-only PDF has no selectable text; "
                                "OCR is required for text replacement."
                            ),
                        )
                    )
                else:
                    outcomes.append(
                        _apply_pdf_replace(pdf, op, resolved_block_targets.get(op.operation_id))
                    )
            elif op.operation_type == "pdf_remove_pages":
                outcomes.append(_apply_pdf_remove_pages(pdf, op))
            elif op.operation_type == "pdf_reorder_pages":
                outcomes.append(_apply_pdf_reorder_pages(pdf, op))
            else:
                outcomes.append(
                    OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="skipped",
                        message=(
                            f"Operation '{op.operation_type}' is not directly supported on PDF; "
                            "convert to DOCX first if full reflow editing is needed."
                        ),
                    )
                )

        return pdf.tobytes(deflate=True), outcomes
    finally:
        pdf.close()


def _apply_pdf_replace(
    pdf: fitz.Document,
    op: EditOperation,
    resolved_target: tuple[int, fitz.Rect] | None = None,
) -> OperationOutcome:
    if not op.old_text or op.new_text is None:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="replace_text requires both old_text and new_text.",
        )
    try:
        op.new_text.encode("cp1252")
    except UnicodeEncodeError:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message=(
                "This PDF replacement contains characters that the built-in PDF font "
                "cannot render safely. Convert to DOCX before making this edit."
            ),
        )

    matches_to_apply: list[tuple[int, fitz.Rect, float]] = []
    if op.page_number is not None and not 1 <= op.page_number <= pdf.page_count:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message=f"Page number {op.page_number} is out of range (1..{pdf.page_count}).",
        )
    if op.target_scope == "page" and op.page_number is None:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="A page-scoped PDF replacement requires page_number.",
        )
    if op.target_scope not in {"all", "body", "page", "block"}:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message=f"PDF replacement scope '{op.target_scope}' is not supported safely.",
        )
    if op.target_scope == "block" and not op.target_block_id:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="A block-scoped PDF replacement requires target_block_id.",
        )
    block_match = re.fullmatch(r"pdf-p(\d+)-b(\d+)", op.target_block_id or "")
    target_block = (int(block_match.group(1)), int(block_match.group(2))) if block_match else None
    if op.target_block_id and target_block is None:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message=f"Unsupported PDF target block ID: {op.target_block_id}.",
        )
    if target_block and target_block[0] < 1:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="PDF target page numbers are 1-based; page 0 is invalid.",
        )
    if target_block and target_block[0] > pdf.page_count:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="The requested PDF target page no longer exists.",
        )
    if target_block and op.page_number and target_block[0] != op.page_number:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="The target block and page number refer to different pages.",
        )
    selected_page = op.page_number or (target_block[0] if target_block else None)
    if resolved_target is not None:
        page_indices = [resolved_target[0]]
    else:
        page_indices = [selected_page - 1] if selected_page else list(range(pdf.page_count))
    for page_idx in page_indices:
        page = pdf.load_page(page_idx)
        clip = resolved_target[1] if resolved_target is not None else None
        if target_block and resolved_target is None:
            text_blocks = [
                b for b in page.get_text("blocks")
                if len(b) >= 7 and b[6] == 0 and str(b[4]).strip()
            ]
            if target_block[1] >= len(text_blocks):
                return OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="failed",
                    message="The requested PDF text block no longer exists in this revision.",
                )
            clip = fitz.Rect(text_blocks[target_block[1]][:4])
        rects = page.search_for(op.old_text, clip=clip) if clip else page.search_for(op.old_text)
        for rect in rects:
            if op.protect_code_and_outputs and _rect_intersects_protected_block(page, rect):
                continue
            font_size = _estimate_font_size(page, rect)
            # Check bounding-box fit: allow up to 12% wider or mild 88% scaling, reject overflow
            text_width = fitz.get_text_length(op.new_text, fontname="helv", fontsize=font_size)
            available_width = rect.width * 1.15
            if text_width > available_width:
                scaled_size = font_size * 0.88
                scaled_width = fitz.get_text_length(
                    op.new_text, fontname="helv", fontsize=scaled_size
                )
                if scaled_width > available_width:
                    return OperationOutcome(
                        operation_id=op.operation_id,
                        operation_type=op.operation_type,
                        status="failed",
                        message=(
                            f"Replacement '{op.new_text[:30]}' overflows bounding box on page "
                            f"{page_idx + 1} ({scaled_width:.1f}pt > {available_width:.1f}pt). "
                            "Rejected to avoid overlapping existing PDF text."
                        ),
                    )
                font_size = scaled_size
            matches_to_apply.append((page_idx, rect, font_size))

    if not matches_to_apply:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="skipped",
            message=f"No unprotected PDF matches found for '{op.old_text[:40]}'.",
        )

    # Apply redaction & reinsertion per page
    pages_grouped: dict[int, list[tuple[fitz.Rect, float]]] = {}
    for page_idx, rect, font_size in matches_to_apply:
        pages_grouped.setdefault(page_idx, []).append((rect, font_size))

    for page_idx, items in pages_grouped.items():
        page = pdf.load_page(page_idx)
        for rect, _ in items:
            page.add_redact_annot(rect, fill=(1, 1, 1))
        page.apply_redactions()
        for rect, font_size in items:
            baseline_y = rect.y1 - max(1.5, rect.height * 0.18)
            page.insert_text(
                fitz.Point(rect.x0, baseline_y),
                op.new_text,
                fontname="helv",
                fontsize=font_size,
                color=(0, 0, 0),
            )

    return OperationOutcome(
        operation_id=op.operation_id,
        operation_type=op.operation_type,
        status="applied",
        changes_count=len(matches_to_apply),
        message=f"Safely replaced {len(matches_to_apply)} PDF occurrence(s).",
    )


def _apply_pdf_remove_pages(pdf: fitz.Document, op: EditOperation) -> OperationOutcome:
    if not op.page_numbers:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="pdf_remove_pages requires page_numbers.",
        )
    unique_pages = sorted(set(op.page_numbers))
    if any(p < 1 or p > pdf.page_count for p in unique_pages):
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message=f"Page numbers {unique_pages} out of range (1..{pdf.page_count}).",
        )
    if len(unique_pages) >= pdf.page_count:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="Cannot remove all pages from a PDF document.",
        )
    for p_num in reversed(unique_pages):
        pdf.delete_page(p_num - 1)
    return OperationOutcome(
        operation_id=op.operation_id,
        operation_type=op.operation_type,
        status="applied",
        changes_count=len(unique_pages),
        message=f"Removed page(s) {unique_pages}.",
    )


def _apply_pdf_reorder_pages(pdf: fitz.Document, op: EditOperation) -> OperationOutcome:
    if not op.page_numbers:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message="pdf_reorder_pages requires page_numbers.",
        )
    expected = list(range(1, pdf.page_count + 1))
    if sorted(op.page_numbers) != expected:
        return OperationOutcome(
            operation_id=op.operation_id,
            operation_type=op.operation_type,
            status="failed",
            message=f"page_numbers must be a permutation of 1..{pdf.page_count}.",
        )
    pdf.select([p - 1 for p in op.page_numbers])
    return OperationOutcome(
        operation_id=op.operation_id,
        operation_type=op.operation_type,
        status="applied",
        changes_count=len(op.page_numbers),
        message=f"Reordered PDF pages to {op.page_numbers}.",
    )
