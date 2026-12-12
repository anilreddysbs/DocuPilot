"""Upload validation, signature checking, ZIP-bomb bounds, and temp workspace management."""

from __future__ import annotations

import io
import re
import shutil
import uuid
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fastapi import HTTPException, UploadFile, status

from app.schemas.document import DocumentFormat

ALLOWED_EXTENSIONS: dict[str, DocumentFormat] = {
    ".docx": "docx",
    ".pdf": "pdf",
}

ALLOWED_MIME_TYPES: dict[DocumentFormat, set[str]] = {
    "docx": {
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/octet-stream",
        "application/zip",
    },
    "pdf": {
        "application/pdf",
        "application/octet-stream",
    },
}

MAX_ZIP_ENTRIES = 2000
MAX_ZIP_UNCOMPRESSED_BYTES = 100 * 1024 * 1024  # 100 MB cap against DOCX ZIP bombs


def sanitize_filename(filename: str | None) -> str:
    """Strip directory traversal and unsafe control characters from an uploaded filename."""
    raw = Path(filename or "document").name
    cleaned = re.sub(r"[\x00-\x1f<>:\"/\\|?*]+", "_", raw).strip(" .")
    return cleaned or "document"


def detect_expected_format(filename: str, content_type: str | None) -> DocumentFormat:
    """Validate file extension and declared MIME type."""
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Unsupported file type. Only .pdf and .docx files are supported.",
        )
    fmt = ALLOWED_EXTENSIONS[ext]
    if content_type:
        normalized_mime = content_type.split(";")[0].strip().lower()
        if normalized_mime and normalized_mime not in ALLOWED_MIME_TYPES[fmt]:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Invalid content type '{normalized_mime}' for {fmt.upper()} file.",
            )
    return fmt


async def read_bounded_upload(upload: UploadFile, max_bytes: int) -> bytes:
    """Read uploaded bytes incrementally and abort early if max_bytes is exceeded."""
    chunks: list[bytes] = []
    total = 0
    chunk_size = 256 * 1024
    while True:
        chunk = await upload.read(chunk_size)
        if not chunk:
            break
        total += len(chunk)
        if total > max_bytes:
            limit_mb = max_bytes // (1024 * 1024)
            raise HTTPException(
                status_code=status.HTTP_413_REQUEST_ENTITY_TOO_LARGE,
                detail=f"File exceeds the maximum allowed upload size of {limit_mb} MB.",
            )
        chunks.append(chunk)
    content = b"".join(chunks)
    if not content:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Uploaded file is empty.",
        )
    return content


def validate_file_signature_and_structure(content: bytes, fmt: DocumentFormat) -> None:
    """Verify magic bytes and basic structural safety (including DOCX ZIP-bomb bounds)."""
    if fmt == "pdf":
        if not content.lstrip().startswith(b"%PDF-"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="File signature does not match a valid PDF document.",
            )
        return

    if not content.startswith(b"PK\x03\x04"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="File signature does not match a valid DOCX archive.",
        )

    try:
        with zipfile.ZipFile(io.BytesIO(content)) as zf:
            infos = zf.infolist()
            if len(infos) > MAX_ZIP_ENTRIES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="DOCX archive contains too many entries.",
                )
            total_uncompressed = sum(info.file_size for info in infos)
            if total_uncompressed > MAX_ZIP_UNCOMPRESSED_BYTES:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="DOCX archive uncompressed content exceeds safety bounds.",
                )
            names = {info.filename for info in infos}
            if "word/document.xml" not in names:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail="Invalid DOCX package: missing word/document.xml.",
                )
    except zipfile.BadZipFile as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Corrupt DOCX archive.",
        ) from exc


@contextmanager
def temp_workspace(base_dir: Path) -> Iterator[Path]:
    """Create and guarantee cleanup of an isolated temporary directory."""
    base_dir.mkdir(parents=True, exist_ok=True)
    workdir = (base_dir / uuid.uuid4().hex).resolve()
    workdir.mkdir(parents=True, exist_ok=True)
    try:
        yield workdir
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
