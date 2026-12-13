"""Run-preserving deterministic DOCX editing and formatting helpers."""

from __future__ import annotations

from docx.document import Document as DocxDocument
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from docx.text.paragraph import Paragraph

from app.agents.reader import _detect_protected_block, _heading_level_from_style
from app.schemas.plan import EditOperation, FormattingOptions, MarginOptions

ALIGNMENT_MAP = {
    "left": WD_ALIGN_PARAGRAPH.LEFT,
    "center": WD_ALIGN_PARAGRAPH.CENTER,
    "right": WD_ALIGN_PARAGRAPH.RIGHT,
    "justify": WD_ALIGN_PARAGRAPH.JUSTIFY,
}


def replace_text_preserving_runs(paragraph: Paragraph, old_text: str, new_text: str) -> int:
    """Replace old_text across Word run boundaries while preserving run formatting."""
    if not old_text:
        return 0

    runs = list(paragraph.runs)
    if not runs:
        if old_text in paragraph.text:
            count = paragraph.text.count(old_text)
            paragraph.text = paragraph.text.replace(old_text, new_text)
            return count
        return 0

    joined = "".join(r.text for r in runs)
    if old_text not in joined:
        return 0

    # Locate all non-overlapping match spans left-to-right
    spans: list[tuple[int, int]] = []
    pos = 0
    while True:
        idx = joined.find(old_text, pos)
        if idx == -1:
            break
        spans.append((idx, idx + len(old_text)))
        pos = idx + len(old_text)

    if not spans:
        return 0

    # Apply right-to-left so earlier run character offsets stay valid
    for start, end in reversed(spans):
        run_offsets: list[tuple[int, int, int]] = []
        cursor = 0
        for r_idx, r in enumerate(runs):
            r_len = len(r.text)
            run_offsets.append((r_idx, cursor, cursor + r_len))
            cursor += r_len

        first_touched = True
        for r_idx, r_start, r_end in run_offsets:
            if r_end <= start or r_start >= end:
                continue
            local_start = max(0, start - r_start)
            local_end = min(r_end - r_start, end - r_start)
            cur_text = runs[r_idx].text
            if first_touched:
                runs[r_idx].text = cur_text[:local_start] + new_text + cur_text[local_end:]
                first_touched = False
            else:
                runs[r_idx].text = cur_text[:local_start] + cur_text[local_end:]

    return len(spans)


def set_paragraph_text_preserving_style(paragraph: Paragraph, new_text: str) -> None:
    """Update a paragraph's text while retaining its first run's formatting."""
    runs = list(paragraph.runs)
    if not runs:
        paragraph.text = new_text
        return
    runs[0].text = new_text
    for extra in runs[1:]:
        extra.text = ""


def is_paragraph_protected(paragraph: Paragraph) -> bool:
    """Return True if a paragraph looks like code or program output."""
    style_name = paragraph.style.name if paragraph.style else None
    font_names = {r.font.name for r in paragraph.runs if r.font and r.font.name}
    protected, _ = _detect_protected_block(paragraph.text, style_name, font_names)
    return protected


def apply_formatting_to_paragraph(
    paragraph: Paragraph,
    formatting: FormattingOptions,
    doc: DocxDocument | None = None,
) -> bool:
    """Apply allowlisted run and paragraph formatting options."""
    changed = False

    if formatting.heading_level is not None and doc is not None:
        style_name = f"Heading {formatting.heading_level}"
        if style_name in [s.name for s in doc.styles]:
            paragraph.style = doc.styles[style_name]
            changed = True

    if formatting.alignment is not None:
        paragraph.alignment = ALIGNMENT_MAP[formatting.alignment]
        changed = True

    if formatting.space_before_pt is not None:
        paragraph.paragraph_format.space_before = Pt(formatting.space_before_pt)
        changed = True

    if formatting.space_after_pt is not None:
        paragraph.paragraph_format.space_after = Pt(formatting.space_after_pt)
        changed = True

    if formatting.line_spacing is not None:
        paragraph.paragraph_format.line_spacing = formatting.line_spacing
        changed = True

    has_run_opts = any(
        val is not None
        for val in (
            formatting.bold,
            formatting.italic,
            formatting.underline,
            formatting.font_name,
            formatting.font_size_pt,
        )
    )
    if has_run_opts:
        if not paragraph.runs and paragraph.text:
            paragraph.add_run(paragraph.text)
        for run in paragraph.runs:
            if formatting.bold is not None:
                run.bold = formatting.bold
                changed = True
            if formatting.italic is not None:
                run.italic = formatting.italic
                changed = True
            if formatting.underline is not None:
                run.underline = formatting.underline
                changed = True
            if formatting.font_name is not None:
                run.font.name = formatting.font_name
                changed = True
            if formatting.font_size_pt is not None:
                run.font.size = Pt(formatting.font_size_pt)
                changed = True

    return changed


def apply_margins_to_document(doc: DocxDocument, margins: MarginOptions) -> int:
    """Apply safe page margins across all document sections."""
    updated = 0
    for section in doc.sections:
        if margins.top_in is not None:
            section.top_margin = Inches(margins.top_in)
        if margins.bottom_in is not None:
            section.bottom_margin = Inches(margins.bottom_in)
        if margins.left_in is not None:
            section.left_margin = Inches(margins.left_in)
        if margins.right_in is not None:
            section.right_margin = Inches(margins.right_in)
        updated += 1
    return updated


def iter_target_paragraphs(doc: DocxDocument, op: EditOperation) -> list[Paragraph]:
    """Resolve matching paragraphs in a DOCX document for an operation's scope and block target."""
    targets: list[Paragraph] = []
    scope = op.target_scope

    # Specific block ID takes priority
    if op.target_block_id:
        if op.target_block_id.startswith("doc-p-"):
            idx = int(op.target_block_id.removeprefix("doc-p-"))
            if 0 <= idx < len(doc.paragraphs):
                para = doc.paragraphs[idx]
                if op.protect_code_and_outputs and is_paragraph_protected(para):
                    return []
                return [para]
        elif op.target_block_id.startswith("doc-t-"):
            parts = op.target_block_id.split("-")
            # doc-t-{t}-r-{r}-c-{c}
            if len(parts) == 7:
                t_i, r_i, c_i = int(parts[2]), int(parts[4]), int(parts[6])
                if 0 <= t_i < len(doc.tables):
                    table = doc.tables[t_i]
                    if 0 <= r_i < len(table.rows) and 0 <= c_i < len(table.rows[r_i].cells):
                        paras = list(table.rows[r_i].cells[c_i].paragraphs)
                        if op.protect_code_and_outputs and any(
                            is_paragraph_protected(p) for p in paras
                        ):
                            return []
                        return paras
        elif op.target_block_id.startswith("doc-s"):
            # doc-s{s}-h-p{p} or doc-s{s}-f-p{p}
            parts = op.target_block_id.split("-")
            if len(parts) == 4:
                s_i = int(parts[1].removeprefix("s"))
                kind_flag = parts[2]
                p_i = int(parts[3].removeprefix("p"))
                if 0 <= s_i < len(doc.sections):
                    container = (
                        doc.sections[s_i].header
                        if kind_flag == "h"
                        else doc.sections[s_i].footer
                    )
                    if 0 <= p_i < len(container.paragraphs):
                        para = container.paragraphs[p_i]
                        if op.protect_code_and_outputs and is_paragraph_protected(para):
                            return []
                        return [para]
        return []

    if scope in {"all", "body", "headings"}:
        for para in doc.paragraphs:
            if not para.text.strip():
                continue
            if op.protect_code_and_outputs and is_paragraph_protected(para):
                continue
            style_name = para.style.name if para.style else None
            is_heading = _heading_level_from_style(style_name) is not None
            if scope == "headings" and not is_heading:
                continue
            targets.append(para)

    if scope in {"all", "tables"}:
        for table in doc.tables:
            for row in table.rows:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        if not para.text.strip():
                            continue
                        if op.protect_code_and_outputs and is_paragraph_protected(para):
                            continue
                        targets.append(para)

    if scope in {"all", "headers"}:
        for section in doc.sections:
            for para in section.header.paragraphs:
                if para.text.strip() and not (
                    op.protect_code_and_outputs and is_paragraph_protected(para)
                ):
                    targets.append(para)

    if scope in {"all", "footers"}:
        for section in doc.sections:
            for para in section.footer.paragraphs:
                if para.text.strip() and not (
                    op.protect_code_and_outputs and is_paragraph_protected(para)
                ):
                    targets.append(para)

    return targets
