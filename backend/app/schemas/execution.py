"""Schemas for deterministic edit execution, QA verification, and diff summaries."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.document import DocumentAnalysis


class OperationOutcome(BaseModel):
    """Execution status for one approved operation."""

    operation_id: str
    operation_type: str
    status: Literal["applied", "skipped", "failed"]
    changes_count: int = 0
    message: str


class DiffChangeItem(BaseModel):
    """Human-readable change item comparing original vs updated block."""

    block_id: str
    change_type: Literal["modified", "added", "removed", "formatted"]
    before_text: str = ""
    after_text: str = ""
    detail: str = ""


class QAReport(BaseModel):
    """Post-edit verification report produced by DocumentQAAgent."""

    passed: bool
    original_sha256: str
    revised_sha256: str
    file_readable: bool
    protected_sections_intact: bool
    operations_applied: int
    operations_skipped: int
    operations_failed: int
    checks: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
    operation_outcomes: list[OperationOutcome] = Field(default_factory=list)


class EditExecutionResponse(BaseModel):
    """Response returned after executing approved edits on a document copy."""

    filename: str
    mime_type: str
    file_base64: str
    sha256: str
    qa_report: QAReport
    analysis: DocumentAnalysis
    diff_items: list[DiffChangeItem] = Field(default_factory=list)
