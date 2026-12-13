"""Endpoints for applying user-approved edit plans deterministically."""

from __future__ import annotations

import base64
import hashlib
import io
import json

import anyio
from docx import Document
from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile, status

from app.agents.editor import ContentEditingAgent
from app.agents.formatter import FormattingAgent
from app.agents.qa import DocumentQAAgent
from app.agents.reader import DocumentReaderAgent
from app.core.config import Settings, get_settings
from app.core.security import SessionPayload, require_authenticated_session
from app.schemas.execution import EditExecutionResponse, OperationOutcome
from app.schemas.plan import EditPlan
from app.services.pdf_editor import apply_pdf_operations
from app.services.upload_validator import (
    detect_expected_format,
    read_bounded_upload,
    sanitize_filename,
    validate_file_signature_and_structure,
)

router = APIRouter(prefix="/edits", tags=["edits"])


def _execute_docx_sync(
    content: bytes,
    filename: str,
    plan: EditPlan,
    approved_ids: set[str],
    max_pages: int,
) -> EditExecutionResponse:
    approved_ops = [op for op in plan.operations if op.operation_id in approved_ids]
    if not approved_ops:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No approved operations selected. Approval is required before editing.",
        )

    reader = DocumentReaderAgent()
    original_analysis = reader.analyze_bytes(content, filename, "docx", max_pages)

    doc = Document(io.BytesIO(content))
    content_agent = ContentEditingAgent()
    formatting_agent = FormattingAgent()

    outcomes: list[OperationOutcome] = []
    outcomes.extend(content_agent.apply_operations(doc, approved_ops))
    outcomes.extend(formatting_agent.apply_operations(doc, approved_ops))

    # Preserve original order of approved operations in outcomes
    outcome_by_id = {o.operation_id: o for o in outcomes}
    ordered_outcomes: list[OperationOutcome] = []
    for op in approved_ops:
        if op.operation_id in outcome_by_id:
            ordered_outcomes.append(outcome_by_id[op.operation_id])
        else:
            ordered_outcomes.append(
                OperationOutcome(
                    operation_id=op.operation_id,
                    operation_type=op.operation_type,
                    status="skipped",
                    message=f"Operation '{op.operation_type}' is not supported for DOCX editing.",
                )
            )

    out_buf = io.BytesIO()
    doc.save(out_buf)
    revised_bytes = out_buf.getvalue()

    qa_agent = DocumentQAAgent(reader=reader)
    qa_report, rev_analysis, diff_items = qa_agent.verify(
        original_bytes=content,
        revised_bytes=revised_bytes,
        filename=filename,
        fmt="docx",
        max_pages=max_pages,
        approved_operations=approved_ops,
        outcomes=ordered_outcomes,
        original_analysis=original_analysis,
    )

    if not qa_report.passed:
        err_list = qa_report.errors or [
            o.message for o in ordered_outcomes if o.status == "failed"
        ]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="Edit verification failed; revision rejected. " + "; ".join(err_list),
        )

    return EditExecutionResponse(
        filename=filename,
        mime_type="application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        file_base64=base64.b64encode(revised_bytes).decode("ascii"),
        sha256=hashlib.sha256(revised_bytes).hexdigest(),
        qa_report=qa_report,
        analysis=rev_analysis,
        diff_items=diff_items,
    )


def _execute_pdf_sync(
    content: bytes,
    filename: str,
    plan: EditPlan,
    approved_ids: set[str],
    max_pages: int,
) -> EditExecutionResponse:
    approved_ops = [op for op in plan.operations if op.operation_id in approved_ids]
    if not approved_ops:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No approved operations selected. Approval is required before editing.",
        )

    reader = DocumentReaderAgent()
    original_analysis = reader.analyze_bytes(content, filename, "pdf", max_pages)

    revised_bytes, outcomes = apply_pdf_operations(content, approved_ops)

    qa_agent = DocumentQAAgent(reader=reader)
    qa_report, rev_analysis, diff_items = qa_agent.verify(
        original_bytes=content,
        revised_bytes=revised_bytes,
        filename=filename,
        fmt="pdf",
        max_pages=max_pages,
        approved_operations=approved_ops,
        outcomes=outcomes,
        original_analysis=original_analysis,
    )

    if not qa_report.passed:
        err_list = qa_report.errors or [
            o.message for o in outcomes if o.status == "failed"
        ]
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="PDF edit verification failed; revision rejected. " + "; ".join(err_list),
        )

    return EditExecutionResponse(
        filename=filename,
        mime_type="application/pdf",
        file_base64=base64.b64encode(revised_bytes).decode("ascii"),
        sha256=hashlib.sha256(revised_bytes).hexdigest(),
        qa_report=qa_report,
        analysis=rev_analysis,
        diff_items=diff_items,
    )


@router.post("/apply", response_model=EditExecutionResponse)
async def apply_approved_edits(
    file: UploadFile = File(...),
    plan_json: str = Form(...),
    approved_operation_ids_json: str = Form(...),
    _session: SessionPayload = Depends(require_authenticated_session),
    settings: Settings = Depends(get_settings),
) -> EditExecutionResponse:
    """Apply explicitly approved operations to a copy of the uploaded document and run QA."""
    safe_name = sanitize_filename(file.filename)
    fmt = detect_expected_format(safe_name, file.content_type)
    content = await read_bounded_upload(file, settings.max_upload_bytes)
    validate_file_signature_and_structure(content, fmt)

    try:
        plan = EditPlan.model_validate_json(plan_json)
        approved_ids_raw = json.loads(approved_operation_ids_json)
        valid_ids = isinstance(approved_ids_raw, list) and all(
            isinstance(x, str) for x in approved_ids_raw
        )
        if not valid_ids:
            raise ValueError("approved_operation_ids_json must be a JSON array of strings.")
        operation_ids = [op.operation_id for op in plan.operations]
        if len(operation_ids) != len(set(operation_ids)):
            raise ValueError("Edit plan contains duplicate operation IDs.")
        if len(approved_ids_raw) != len(set(approved_ids_raw)):
            raise ValueError("Approval list contains duplicate operation IDs.")
        if set(approved_ids_raw) - set(operation_ids):
            raise ValueError("Approval list contains operation IDs that are not in this plan.")
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid edit plan payload: {exc}",
        ) from exc

    actual_sha256 = hashlib.sha256(content).hexdigest()
    if plan.document_format != fmt:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="The edit plan format does not match the uploaded document.",
        )
    if not plan.source_sha256 or plan.source_sha256 != actual_sha256:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=(
                "This edit plan belongs to a different document revision. "
                "Generate a fresh plan before applying edits."
            ),
        )

    runner = _execute_docx_sync if fmt == "docx" else _execute_pdf_sync
    return await anyio.to_thread.run_sync(
        runner,
        content,
        safe_name,
        plan,
        set(approved_ids_raw),
        settings.max_document_pages,
    )
