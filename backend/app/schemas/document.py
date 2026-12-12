"""Document analysis, extraction, and block schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

DocumentFormat = Literal["docx", "pdf"]
BlockKind = Literal["heading", "paragraph", "table_cell", "header", "footer", "pdf_block"]


class TextBlock(BaseModel):
    """Stable reference to an extracted text unit in a document."""

    block_id: str
    kind: BlockKind
    text: str
    page_number: int | None = None
    bbox: list[float] | None = None
    style_name: str | None = None
    heading_level: int | None = None
    is_protected: bool = False
    protection_reason: str | None = None
    section_index: int | None = None
    paragraph_index: int | None = None
    table_index: int | None = None
    row_index: int | None = None
    col_index: int | None = None


class TableSummary(BaseModel):
    """Summary of an extracted table."""

    table_id: str
    table_index: int
    rows: int
    cols: int
    preview_rows: list[list[str]] = Field(default_factory=list)


class SectionSummary(BaseModel):
    """Summary of a DOCX section's header and footer presence."""

    section_index: int
    has_header: bool
    has_footer: bool
    header_text: str = ""
    footer_text: str = ""


class DocumentMetadata(BaseModel):
    """Safe extracted document metadata."""

    title: str = ""
    author: str = ""
    subject: str = ""
    creator: str = ""


class DocumentAnalysis(BaseModel):
    """Structured Document Reader output."""

    document_id: str
    filename: str
    format: DocumentFormat
    file_size_bytes: int
    sha256: str
    page_count: int
    is_searchable: bool
    is_scanned: bool
    scanned_pages: list[int] = Field(default_factory=list)
    metadata: DocumentMetadata = Field(default_factory=DocumentMetadata)
    headings: list[TextBlock] = Field(default_factory=list)
    blocks: list[TextBlock] = Field(default_factory=list)
    tables: list[TableSummary] = Field(default_factory=list)
    sections: list[SectionSummary] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    total_words: int = 0
    total_chars: int = 0
