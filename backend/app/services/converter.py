"""LibreOffice DOCX-to-PDF and verified PDF-to-DOCX format conversion services."""

from __future__ import annotations

import importlib.util
import io
import os
import subprocess
import sys
import threading
from pathlib import Path

import fitz
from docx import Document
from fastapi import HTTPException, status

from app.core.config import Settings
from app.services.upload_validator import temp_workspace

_CONVERSION_SEMAPHORE_LOCK = threading.Lock()
_CONVERSION_SEMAPHORES: dict[int, threading.BoundedSemaphore] = {}


def _get_semaphore(limit: int) -> threading.BoundedSemaphore:
    with _CONVERSION_SEMAPHORE_LOCK:
        sem = _CONVERSION_SEMAPHORES.get(limit)
        if sem is None:
            sem = threading.BoundedSemaphore(limit)
            _CONVERSION_SEMAPHORES[limit] = sem
        return sem


def convert_docx_to_pdf_bytes(docx_bytes: bytes, settings: Settings) -> tuple[bytes, list[str]]:
    """Convert DOCX bytes to PDF bytes using local LibreOffice headless in a temp workspace."""
    soffice = settings.detect_libreoffice_binary()
    if not soffice:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LibreOffice (soffice) is not installed or configured on this server.",
        )

    sem = _get_semaphore(settings.max_concurrent_conversions)
    acquired = sem.acquire(timeout=settings.conversion_timeout_seconds)
    if not acquired:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document conversion queue is busy. Please retry in a moment.",
        )

    try:
        with temp_workspace(settings.docupilot_temp_dir) as workdir:
            input_path = workdir / "input.docx"
            input_path.write_bytes(docx_bytes)

            cmd = [
                soffice,
                "--headless",
                "--norestore",
                "--nofirststartwizard",
                "--nodefault",
                "--convert-to",
                "pdf",
                "--outdir",
                str(workdir),
                str(input_path),
            ]
            if os.name != "nt":
                profile_dir = settings.docupilot_temp_dir / "_lo_profile"
                profile_dir.mkdir(parents=True, exist_ok=True)
                cmd.insert(4, f"-env:UserInstallation={profile_dir.resolve().as_uri()}")
            try:
                proc = subprocess.run(
                    cmd,
                    capture_output=True,
                    text=True,
                    timeout=settings.conversion_timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="LibreOffice DOCX-to-PDF conversion timed out.",
                ) from exc

            pdf_path = workdir / "input.pdf"
            if proc.returncode != 0 or not pdf_path.is_file():
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="LibreOffice conversion failed to produce a valid PDF.",
                )

            pdf_bytes = pdf_path.read_bytes()
            if len(pdf_bytes) > settings.max_upload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Converted PDF exceeds the configured file-size limit.",
                )
            if not pdf_bytes.startswith(b"%PDF-"):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Converted output did not pass PDF signature validation.",
                )
            try:
                with fitz.open(stream=pdf_bytes, filetype="pdf") as converted_pdf:
                    if converted_pdf.page_count > settings.max_document_pages:
                        raise HTTPException(
                            status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                            detail=(
                                f"Converted PDF has {converted_pdf.page_count} pages, exceeding "
                                f"the configured limit of {settings.max_document_pages}."
                            ),
                        )
            except fitz.FileDataError as exc:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="Converted PDF failed structural validation.",
                ) from exc

            return pdf_bytes, [
                "DOCX converted to PDF using LibreOffice headless; "
                "inspect layout before submission."
            ]
    finally:
        sem.release()


def convert_pdf_to_docx_bytes(pdf_bytes: bytes, settings: Settings) -> tuple[bytes, list[str]]:
    """Convert searchable PDF bytes to DOCX bytes using pdf2docx in an isolated workspace."""
    if importlib.util.find_spec("pdf2docx") is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="PDF-to-DOCX conversion library (pdf2docx) is not installed.",
        )

    sem = _get_semaphore(settings.max_concurrent_conversions)
    acquired = sem.acquire(timeout=settings.conversion_timeout_seconds)
    if not acquired:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Document conversion queue is busy. Please retry in a moment.",
        )

    try:
        with temp_workspace(settings.docupilot_temp_dir) as workdir:
            pdf_path = Path(workdir) / "input.pdf"
            docx_path = Path(workdir) / "output.docx"
            pdf_path.write_bytes(pdf_bytes)

            # Run conversion in a child process: timing out a thread would leave
            # the converter running and consuming the worker.
            script = (
                "from pdf2docx import Converter; import sys; "
                "c=Converter(sys.argv[1]); c.convert(sys.argv[2]); c.close()"
            )
            try:
                # nosemgrep: python.lang.security.audit.dangerous-subprocess-use-audit
                # Fixed interpreter and constant script; user-controlled paths are argv
                # values (not shell text), and shell=True is intentionally never used.
                proc = subprocess.run(
                    [sys.executable, "-c", script, str(pdf_path), str(docx_path)],
                    capture_output=True,
                    text=True,
                    timeout=settings.conversion_timeout_seconds,
                    check=False,
                )
            except subprocess.TimeoutExpired as exc:
                raise HTTPException(
                    status_code=status.HTTP_504_GATEWAY_TIMEOUT,
                    detail="PDF-to-DOCX conversion timed out.",
                ) from exc
            if proc.returncode != 0:
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail=(
                        "PDF-to-DOCX conversion failed. Verify that the PDF is readable "
                        "and try again."
                    ),
                )

            if not docx_path.is_file():
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="PDF-to-DOCX conversion did not produce an output file.",
                )

            out_bytes = docx_path.read_bytes()
            if len(out_bytes) > settings.max_upload_bytes:
                raise HTTPException(
                    status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                    detail="Converted DOCX exceeds the configured file-size limit.",
                )
            # Verify generated DOCX opens cleanly
            Document(io.BytesIO(out_bytes))

            return out_bytes, [
                "Approximate conversion: PDF-to-DOCX layout, equations, or columns may shift. "
                "Preview and verify every page before submission."
            ]
    finally:
        sem.release()
