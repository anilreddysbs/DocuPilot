"""Document Reader Agent: extracts DOCX/PDF structure, blocks, tables, and scan state."""

from __future__ import annotations

import hashlib
import io
import re
import uuid

import fitz
from docx import Document
from fastapi import HTTPException, status

from app.schemas.document import (
    DocumentAnalysis,
    DocumentFormat,
    DocumentMetadata,
    SectionSummary,
    TableSummary,
    TextBlock,
)

CODE_OR_OUTPUT_MARKERS = re.compile(
    r"(^|\b)(#include\s*<|import\s+\w+|def\s+\w+\(|public\s+static\s+void|console\.log|"
    r"printf\s*\(|cout\s*<<|SELECT\s+.+\s+FROM|Output\s*:|Result\s*:|Exception|Traceback|"
    r"C:\\>|PS\s+C:\\|\$\s+\w+)",
    re.IGNORECASE,
)

MONO_FONT_HINTS = ("courier", "consolas", "monospace", "fira code", "jetbrains", "menlo", "monaco")


def _detect_protected_block(
    text: str,
    style_name: str | None = None,
    font_names: set[str] | None = None,
) -> tuple[bool, str | None]:
    """Heuristically detect code or output blocks that should be protected by default."""
    normalized_style = (style_name or "").lower()
    if any(token in normalized_style for token in ("code", "preformatted", "listing", "verbatim")):
        return True, "Code/verbatim paragraph style"
    if font_names and any(any(hint in fn.lower() for hint in MONO_FONT_HINTS) for fn in font_names):
        return True, "Monospace font (likely code or terminal output)"
    if CODE_OR_OUTPUT_MARKERS.search(text):
        return True, "Detected code or program output pattern"
    return False, None


def _heading_level_from_style(style_name: str | None) -> int | None:
    if not style_name:
        return None
    match = re.match(r"^\s*Heading\s+([1-9])\b", style_name, re.IGNORECASE)
    if match:
        return int(match.group(1))
    if style_name.strip().lower() == "title":
        return 0
    return None


class DocumentReaderAgent:
    """Stateless reader agent that inspects DOCX and PDF bytes into a DocumentAnalysis."""

    def analyze_bytes(
        self,
        content: bytes,
        filename: str,
        fmt: DocumentFormat,
        max_pages: int,
        document_id: str | None = None,
    ) -> DocumentAnalysis:
        doc_id = document_id or uuid.uuid4().hex
        sha256 = hashlib.sha256(content).hexdigest()
        if fmt == "docx":
            return self._analyze_docx(content, filename, sha256, max_pages, doc_id)
        return self._analyze_pdf(content, filename, sha256, max_pages, doc_id)

    def _analyze_docx(
        self,
        content: bytes,
        filename: str,
        sha256: str,
        max_pages: int,
        doc_id: str,
    ) -> DocumentAnalysis:
        try:
            doc = Document(io.BytesIO(content))
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unable to parse DOCX document. The file may be corrupted or encrypted.",
            ) from exc

        props = doc.core_properties
        metadata = DocumentMetadata(
            title=props.title or "",
            author=props.author or "",
            subject=props.subject or "",
            creator="python-docx",
        )

        blocks: list[TextBlock] = []
        headings: list[TextBlock] = []
        tables: list[TableSummary] = []
        sections: list[SectionSummary] = []
        warnings: list[str] = []

        # Sections: headers & footers
        for s_idx, section in enumerate(doc.sections):
            header_texts = [p.text.strip() for p in section.header.paragraphs if p.text.strip()]
            footer_texts = [p.text.strip() for p in section.footer.paragraphs if p.text.strip()]
            header_joined = "\n".join(header_texts)
            footer_joined = "\n".join(footer_texts)
            sections.append(
                SectionSummary(
                    section_index=s_idx,
                    has_header=bool(header_joined),
                    has_footer=bool(footer_joined),
                    header_text=header_joined,
                    footer_text=footer_joined,
                )
            )
            for p_idx, para in enumerate(section.header.paragraphs):
                if para.text.strip():
                    style_name = para.style.name if para.style else None
                    font_names = {r.font.name for r in para.runs if r.font and r.font.name}
                    is_protected, protection_reason = _detect_protected_block(
                        para.text, style_name, font_names
                    )
                    blocks.append(
                        TextBlock(
                            block_id=f"doc-s{s_idx}-h-p{p_idx}",
                            kind="header",
                            text=para.text,
                            style_name=para.style.name if para.style else None,
                            is_protected=is_protected,
                            protection_reason=protection_reason,
                            section_index=s_idx,
                            paragraph_index=p_idx,
                        )
                    )
            for p_idx, para in enumerate(section.footer.paragraphs):
                if para.text.strip():
                    style_name = para.style.name if para.style else None
                    font_names = {r.font.name for r in para.runs if r.font and r.font.name}
                    is_protected, protection_reason = _detect_protected_block(
                        para.text, style_name, font_names
                    )
                    blocks.append(
                        TextBlock(
                            block_id=f"doc-s{s_idx}-f-p{p_idx}",
                            kind="footer",
                            text=para.text,
                            style_name=para.style.name if para.style else None,
                            is_protected=is_protected,
                            protection_reason=protection_reason,
                            section_index=s_idx,
                            paragraph_index=p_idx,
                        )
                    )

        # Body paragraphs
        for p_idx, para in enumerate(doc.paragraphs):
            text = para.text
            if not text.strip():
                continue
            style_name = para.style.name if para.style else None
            heading_level = _heading_level_from_style(style_name)
            run_fonts = {r.font.name for r in para.runs if r.font and r.font.name}
            is_protected, protection_reason = _detect_protected_block(text, style_name, run_fonts)
            kind = "heading" if heading_level is not None else "paragraph"
            block = TextBlock(
                block_id=f"doc-p-{p_idx}",
                kind=kind,
                text=text,
                style_name=style_name,
                heading_level=heading_level,
                is_protected=is_protected,
                protection_reason=protection_reason,
                paragraph_index=p_idx,
            )
            blocks.append(block)
            if heading_level is not None:
                headings.append(block)

        # Tables
        for t_idx, table in enumerate(doc.tables):
            rows_count = len(table.rows)
            cols_count = max((len(r.cells) for r in table.rows), default=0)
            preview_rows: list[list[str]] = []
            for r_idx, row in enumerate(table.rows):
                row_values: list[str] = []
                for c_idx, cell in enumerate(row.cells):
                    cell_text = cell.text.strip()
                    if r_idx < 5:
                        row_values.append(cell_text[:120])
                    if cell_text:
                        is_protected, protection_reason = _detect_protected_block(cell_text)
                        blocks.append(
                            TextBlock(
                                block_id=f"doc-t-{t_idx}-r-{r_idx}-c-{c_idx}",
                                kind="table_cell",
                                text=cell.text,
                                is_protected=is_protected,
                                protection_reason=protection_reason,
                                table_index=t_idx,
                                row_index=r_idx,
                                col_index=c_idx,
                            )
                        )
                if r_idx < 5:
                    preview_rows.append(row_values)

            tables.append(
                TableSummary(
                    table_id=f"doc-t-{t_idx}",
                    table_index=t_idx,
                    rows=rows_count,
                    cols=cols_count,
                    preview_rows=preview_rows,
                )
            )
            if any(cell.tables for row in table.rows for cell in row.cells):
                warnings.append(
                    f"Table {t_idx + 1} contains nested tables. Nested table content is not "
                    "fully editable yet; review those cells manually before exporting."
                )

        all_text = "\n".join(b.text for b in blocks)
        words = len(all_text.split())
        # Rough page estimate for DOCX when LibreOffice isn't run at analysis time
        estimated_pages = max(1, (words + 349) // 350)
        if estimated_pages > max_pages:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=(
                    f"Estimated DOCX length (~{estimated_pages} pages) exceeds "
                    f"limit of {max_pages} pages."
                ),
            )

        if not blocks:
            warnings.append("Document contains no extractable text paragraphs or table cells.")

        return DocumentAnalysis(
            document_id=doc_id,
            filename=filename,
            format="docx",
            file_size_bytes=len(content),
            sha256=sha256,
            page_count=estimated_pages,
            is_searchable=True,
            is_scanned=False,
            scanned_pages=[],
            metadata=metadata,
            headings=headings,
            blocks=blocks,
            tables=tables,
            sections=sections,
            warnings=warnings,
            total_words=words,
            total_chars=len(all_text),
        )

    def _analyze_pdf(
        self,
        content: bytes,
        filename: str,
        sha256: str,
        max_pages: int,
        doc_id: str,
    ) -> DocumentAnalysis:
        try:
            pdf = fitz.open(stream=content, filetype="pdf")
        except Exception as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Unable to parse PDF document. The file may be corrupted.",
            ) from exc

        try:
            if pdf.is_encrypted:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Encrypted/password-protected PDFs are not supported.",
                )

            page_count = pdf.page_count
            if page_count <= 0:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="PDF contains zero pages.",
                )
            if page_count > max_pages:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"PDF has {page_count} pages, exceeding the limit of {max_pages} pages.",
                )

            raw_meta = pdf.metadata or {}
            metadata = DocumentMetadata(
                title=str(raw_meta.get("title") or ""),
                author=str(raw_meta.get("author") or ""),
                subject=str(raw_meta.get("subject") or ""),
                creator=str(raw_meta.get("creator") or ""),
            )

            blocks: list[TextBlock] = []
            headings: list[TextBlock] = []
            scanned_pages: list[int] = []
            warnings: list[str] = []

            for page_idx in range(page_count):
                page = pdf.load_page(page_idx)
                page_num = page_idx + 1
                raw_blocks = page.get_text("blocks")
                page_text_chars = 0
                block_seq = 0
                for raw_block in raw_blocks:
                    # (x0, y0, x1, y1, text, block_no, block_type)
                    if len(raw_block) < 7 or raw_block[6] != 0:
                        continue
                    text = str(raw_block[4]).strip()
                    if not text:
                        continue
                    page_text_chars += len(text)
                    is_protected, protection_reason = _detect_protected_block(text)
                    tb = TextBlock(
                        block_id=f"pdf-p{page_num}-b{block_seq}",
                        kind="pdf_block",
                        text=text,
                        page_number=page_num,
                        bbox=[round(float(v), 2) for v in raw_block[:4]],
                        is_protected=is_protected,
                        protection_reason=protection_reason,
                    )
                    blocks.append(tb)
                    block_seq += 1

                images = page.get_images(full=False)
                if page_text_chars < 15 and images:
                    scanned_pages.append(page_num)

            # Extract TOC entries as headings if present
            toc = pdf.get_toc(simple=True)
            for idx, item in enumerate(toc[:100]):
                level, title, page_num = item[0], item[1], item[2]
                headings.append(
                    TextBlock(
                        block_id=f"pdf-toc-{idx}",
                        kind="heading",
                        text=str(title),
                        page_number=int(page_num) if page_num else None,
                        heading_level=int(level),
                    )
                )

            all_text = "\n".join(b.text for b in blocks)
            is_searchable = len(all_text.strip()) >= 15
            is_scanned = len(scanned_pages) > 0 or not is_searchable

            if not is_searchable:
                warnings.append(
                    "No selectable text detected. This appears to be a scanned/image-based PDF; "
                    "OCR is not enabled in the MVP."
                )
            elif scanned_pages:
                warnings.append(
                    f"Pages {scanned_pages} appear to be scanned/image-only and cannot be "
                    "edited directly as text."
                )

            return DocumentAnalysis(
                document_id=doc_id,
                filename=filename,
                format="pdf",
                file_size_bytes=len(content),
                sha256=sha256,
                page_count=page_count,
                is_searchable=is_searchable,
                is_scanned=is_scanned,
                scanned_pages=scanned_pages,
                metadata=metadata,
                headings=headings,
                blocks=blocks,
                tables=[],
                sections=[],
                warnings=warnings,
                total_words=len(all_text.split()),
                total_chars=len(all_text),
            )
        finally:
            pdf.close()
