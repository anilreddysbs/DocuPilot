"""Common typed workflow state shared across DocuPilot's specialized agents."""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field

from app.schemas.document import DocumentAnalysis

WorkflowStage = Literal[
    "uploaded",
    "analyzed",
    "planned",
    "approved",
    "edited",
    "formatted",
    "qa_verified",
    "exported",
    "failed",
]


class AgentWorkflowState(BaseModel):
    """Typed state passed across Reader -> Planner -> Editor -> Formatter -> QA -> Export."""

    stage: WorkflowStage = "uploaded"
    document_id: str
    analysis: DocumentAnalysis | None = None
    user_prompt: str = ""
    plan: dict[str, Any] | None = None
    approved_operation_ids: list[str] = Field(default_factory=list)
    qa_report: dict[str, Any] | None = None
    warnings: list[str] = Field(default_factory=list)
    errors: list[str] = Field(default_factory=list)
