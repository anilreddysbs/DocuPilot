"""Export and format conversion endpoints."""

from __future__ import annotations

import base64

import anyio
from fastapi import APIRouter, Depends, File, Form, UploadFile
from fastapi.responses import Response
from pydantic import BaseModel

from app.agents.exporter import ExportAgent, ExportResult
from app.agents.reader import DocumentReaderAgent
from app.core.config import Settings, get_settings
from app.core.security import SessionPayload, require_authenticated_session
from app.schemas.document import DocumentFormat
from app.services.upload_validator import (
    detect_expected_format,
    read_bounded_upload,
    sanitize_filename,
    validate_file_signature_and_structure,
)

router = APIRouter(prefix="/exports", tags=["exports"])


class ConvertResponse(BaseModel):
    """JSON response with converted bytes + explicit approximation warnings."""

    export: ExportResult
    file_base64: str


@router.post("/convert", response_model=ConvertResponse)
async def convert_document_endpoint(
    file: UploadFile = File(...),
    target_format: DocumentFormat = Form(...),
    _session: SessionPayload = Depends(require_authenticated_session),
    settings: Settings = Depends(get_settings),
) -> ConvertResponse:
    """Convert or validate an uploaded revision into the requested DOCX/PDF export format."""
    safe_name = sanitize_filename(file.filename)
    source_fmt = detect_expected_format(safe_name, file.content_type)
    content = await read_bounded_upload(file, settings.max_upload_bytes)
    validate_file_signature_and_structure(content, source_fmt)
    await anyio.to_thread.run_sync(
        DocumentReaderAgent().analyze_bytes,
        content,
        safe_name,
        source_fmt,
        settings.max_document_pages,
    )

    agent = ExportAgent()
    out_bytes, export_meta = await anyio.to_thread.run_sync(
        agent.export_document,
        content,
        safe_name,
        source_fmt,
        target_format,
        settings,
    )
    return ConvertResponse(
        export=export_meta,
        file_base64=base64.b64encode(out_bytes).decode("ascii"),
    )


@router.post("/download")
async def download_exported_document(
    file: UploadFile = File(...),
    target_format: DocumentFormat = Form(...),
    _session: SessionPayload = Depends(require_authenticated_session),
    settings: Settings = Depends(get_settings),
) -> Response:
    """Stream validated/converted DOCX or PDF bytes directly as a downloadable attachment."""
    safe_name = sanitize_filename(file.filename)
    source_fmt = detect_expected_format(safe_name, file.content_type)
    content = await read_bounded_upload(file, settings.max_upload_bytes)
    validate_file_signature_and_structure(content, source_fmt)
    await anyio.to_thread.run_sync(
        DocumentReaderAgent().analyze_bytes,
        content,
        safe_name,
        source_fmt,
        settings.max_document_pages,
    )

    agent = ExportAgent()
    out_bytes, export_meta = await anyio.to_thread.run_sync(
        agent.export_document,
        content,
        safe_name,
        source_fmt,
        target_format,
        settings,
    )
    headers = {
        "Content-Disposition": f'attachment; filename="{export_meta.filename}"',
        "X-DocuPilot-Approximate": "true" if export_meta.is_approximate else "false",
    }
    return Response(
        content=out_bytes,
        media_type=export_meta.mime_type,
        headers=headers,
    )
