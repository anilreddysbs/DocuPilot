"""Strict Pydantic schemas for AI-generated edit plans and user approval."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.ai import ModelExecutionInfo
from app.schemas.document import DocumentAnalysis, DocumentFormat

OperationType = Literal[
    "replace_text",
    "rewrite_paragraph",
    "fix_grammar_spelling",
    "format_heading",
    "format_text",
    "format_paragraph",
    "set_page_margins",
    "edit_header_footer",
    "edit_table_cell",
    "pdf_remove_pages",
    "pdf_reorder_pages",
    "convert_pdf_to_docx",
]

OperationScope = Literal[
    "all",
    "body",
    "headings",
    "tables",
    "headers",
    "footers",
    "block",
    "page",
]

AlignmentOption = Literal["left", "center", "right", "justify"]


class FormattingOptions(BaseModel):
    """Allowlisted deterministic formatting attributes."""

    bold: bool | None = None
    italic: bool | None = None
    underline: bool | None = None
    font_name: str | None = Field(default=None, max_length=64)
    font_size_pt: float | None = Field(default=None, ge=6.0, le=72.0)
    heading_level: int | None = Field(default=None, ge=1, le=6)
    alignment: AlignmentOption | None = None
    space_before_pt: float | None = Field(default=None, ge=0.0, le=72.0)
    space_after_pt: float | None = Field(default=None, ge=0.0, le=72.0)
    line_spacing: float | None = Field(default=None, ge=0.8, le=3.0)


class MarginOptions(BaseModel):
    """Page margin values in inches (safe printable bounds)."""

    top_in: float | None = Field(default=None, ge=0.25, le=3.0)
    bottom_in: float | None = Field(default=None, ge=0.25, le=3.0)
    left_in: float | None = Field(default=None, ge=0.25, le=3.0)
    right_in: float | None = Field(default=None, ge=0.25, le=3.0)


class EditOperation(BaseModel):
    """Single validated, allowlisted document operation."""

    operation_id: str = Field(min_length=1, max_length=64)
    operation_type: OperationType
    description: str = Field(min_length=1, max_length=500)
    target_scope: OperationScope = "all"
    target_block_id: str | None = Field(default=None, max_length=64)
    page_number: int | None = Field(default=None, ge=1, le=500)
    table_index: int | None = Field(default=None, ge=0, le=200)
    row_index: int | None = Field(default=None, ge=0, le=500)
    col_index: int | None = Field(default=None, ge=0, le=100)
    old_text: str | None = Field(default=None, max_length=4000)
    new_text: str | None = Field(default=None, max_length=4000)
    formatting: FormattingOptions | None = None
    page_margins: MarginOptions | None = None
    page_numbers: list[int] | None = None
    expected_matches: int = Field(default=1, ge=0, le=500)
    protect_code_and_outputs: bool = True
    risks: list[str] = Field(default_factory=list)
    requires_confirmation: bool = True
    ambiguous: bool = False


class UnsupportedOperationNote(BaseModel):
    """Explicitly surfaced unsupported or unsafe requested action."""

    requested_action: str
    reason: str


class GeminiPlanDraft(BaseModel):
    """Schema requested directly from Gemini structured output."""

    summary: str = Field(min_length=1, max_length=1000)
    operations: list[EditOperation] = Field(default_factory=list, max_length=25)
    unsupported_operations: list[UnsupportedOperationNote] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    protected_sections_note: str = (
        "Program code blocks and execution outputs remain protected unless explicitly targeted."
    )
    warnings: list[str] = Field(default_factory=list)


class EditPlan(BaseModel):
    """Validated, enriched editing plan returned to the UI for user approval."""

    plan_id: str
    document_id: str
    document_format: DocumentFormat
    source_sha256: str = Field(min_length=64, max_length=64, pattern=r"^[a-fA-F0-9]{64}$")
    summary: str
    operations: list[EditOperation]
    unsupported_operations: list[UnsupportedOperationNote] = Field(default_factory=list)
    conflicts: list[str] = Field(default_factory=list)
    clarification_questions: list[str] = Field(default_factory=list)
    protected_sections_note: str
    warnings: list[str] = Field(default_factory=list)
    model_used: str
    execution_info: ModelExecutionInfo | None = None
    requires_approval: bool = True


class PlanRequest(BaseModel):
    """Client request to generate an edit plan from natural-language prompt and analysis."""

    prompt: str = Field(min_length=3, max_length=4000)
    analysis: DocumentAnalysis
