"""Document upload analysis endpoints (stateless, temp-dir safe)."""

from __future__ import annotations

import anyio
from fastapi import APIRouter, Depends, File, UploadFile

from app.agents.reader import DocumentReaderAgent
from app.core.config import Settings, get_settings
from app.core.logging import get_logger
from app.core.security import SessionPayload, require_authenticated_session
from app.schemas.document import DocumentAnalysis
from app.services.upload_validator import (
    detect_expected_format,
    read_bounded_upload,
    sanitize_filename,
    validate_file_signature_and_structure,
)

logger = get_logger(__name__)
router = APIRouter(prefix="/documents", tags=["documents"])


def get_reader_agent() -> DocumentReaderAgent:
    return DocumentReaderAgent()


@router.post("/analyze", response_model=DocumentAnalysis)
async def analyze_uploaded_document(
    file: UploadFile = File(...),
    _session: SessionPayload = Depends(require_authenticated_session),
    settings: Settings = Depends(get_settings),
    reader: DocumentReaderAgent = Depends(get_reader_agent),
) -> DocumentAnalysis:
    """Validate an uploaded PDF/DOCX and extract its structured DocumentAnalysis."""
    safe_name = sanitize_filename(file.filename)
    fmt = detect_expected_format(safe_name, file.content_type)
    content = await read_bounded_upload(file, settings.max_upload_bytes)
    validate_file_signature_and_structure(content, fmt)

    analysis = await anyio.to_thread.run_sync(
        reader.analyze_bytes,
        content,
        safe_name,
        fmt,
        settings.max_document_pages,
    )
    logger.info(
        "Analyzed document format=%s pages=%d blocks=%d scanned=%s",
        analysis.format,
        analysis.page_count,
        len(analysis.blocks),
        analysis.is_scanned,
    )
    return analysis
