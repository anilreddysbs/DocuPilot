"""Conversion & Export Agent: validates and prepares DOCX/PDF exports safely."""

from __future__ import annotations

import hashlib
import io
from pathlib import Path

import fitz
from docx import Document
from pydantic import BaseModel, Field

from app.core.config import Settings
from app.schemas.document import DocumentFormat
from app.services.converter import convert_docx_to_pdf_bytes, convert_pdf_to_docx_bytes


class ExportResult(BaseModel):
    """Validated export file metadata and conversion notes."""

    filename: str
    target_format: DocumentFormat
    mime_type: str
    sha256: str
    file_size_bytes: int
    is_approximate: bool = False
    warnings: list[str] = Field(default_factory=list)


class ExportAgent:
    """Handles format validation, LibreOffice/pdf2docx conversion, and export preparation."""

    def export_document(
        self,
        content: bytes,
        source_filename: str,
        source_format: DocumentFormat,
        target_format: DocumentFormat,
        settings: Settings,
    ) -> tuple[bytes, ExportResult]:
        stem = Path(source_filename).stem or "document"
        out_name = f"{stem}.{target_format}"

        if source_format == target_format:
            self._validate_output_bytes(content, target_format)
            mime = (
                "application/pdf"
                if target_format == "pdf"
                else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
            )
            return content, ExportResult(
                filename=out_name,
                target_format=target_format,
                mime_type=mime,
                sha256=hashlib.sha256(content).hexdigest(),
                file_size_bytes=len(content),
                is_approximate=False,
                warnings=[],
            )

        if source_format == "docx" and target_format == "pdf":
            converted, warnings = convert_docx_to_pdf_bytes(content, settings)
            self._validate_output_bytes(converted, "pdf")
            return converted, ExportResult(
                filename=out_name,
                target_format="pdf",
                mime_type="application/pdf",
                sha256=hashlib.sha256(converted).hexdigest(),
                file_size_bytes=len(converted),
                is_approximate=True,
                warnings=warnings,
            )

        if source_format == "pdf" and target_format == "docx":
            converted, warnings = convert_pdf_to_docx_bytes(content, settings)
            self._validate_output_bytes(converted, "docx")
            return converted, ExportResult(
                filename=out_name,
                target_format="docx",
                mime_type=(
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
                ),
                sha256=hashlib.sha256(converted).hexdigest(),
                file_size_bytes=len(converted),
                is_approximate=True,
                warnings=warnings,
            )

        raise ValueError(f"Unsupported export conversion {source_format} -> {target_format}.")

    def _validate_output_bytes(self, content: bytes, fmt: DocumentFormat) -> None:
        if fmt == "docx":
            Document(io.BytesIO(content))
            return
        pdf = fitz.open(stream=content, filetype="pdf")
        try:
            if pdf.page_count <= 0:
                raise ValueError("Exported PDF has zero pages.")
        finally:
            pdf.close()
