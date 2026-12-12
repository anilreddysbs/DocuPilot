"""Phase 2 tests: upload validation, DOCX/PDF DocumentReaderAgent, and scanned PDF detection."""

from __future__ import annotations

import io
import zipfile

import fitz
from docx import Document
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


def make_client() -> TestClient:
    settings = Settings(
        APP_ENV="test",
        APP_ACCESS_PASSWORD="test-password",
        SESSION_SECRET="test-session-secret-1234567890",
        MAX_UPLOAD_MB=1,
        MAX_DOCUMENT_PAGES=5,
    )
    app = create_app(settings)
    client = TestClient(app)
    resp = client.post("/api/auth/login", json={"password": "test-password"})
    assert resp.status_code == 200
    return client


def build_sample_docx() -> bytes:
    doc = Document()
    doc.core_properties.title = "Lab Manual 1"
    doc.sections[0].header.paragraphs[0].text = "ABC Institute of Technology"
    doc.sections[0].footer.paragraphs[0].text = "Page 1"
    doc.add_heading("Experiment 1: Binary Search", level=1)
    doc.add_paragraph("Aim: Implement binary search in Python.")
    code_para = doc.add_paragraph("def binary_search(arr, x):\n    return -1")
    code_para.runs[0].font.name = "Consolas"
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Input"
    table.cell(0, 1).text = "Output"
    table.cell(1, 0).text = "[1, 2, 3]"
    table.cell(1, 1).text = "Found"
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def build_searchable_pdf(pages: int = 2) -> bytes:
    pdf = fitz.open()
    for i in range(pages):
        page = pdf.new_page()
        page.insert_text(
            (72, 72),
            f"Experiment {i + 1}\nStudent Name: Sample Student\nCollege: ABC",
        )
    pdf.set_toc([[1, "Experiment 1", 1]])
    data = pdf.tobytes()
    pdf.close()
    return data


def build_scanned_pdf() -> bytes:
    pdf = fitz.open()
    page = pdf.new_page(width=200, height=200)
    # Create a tiny 10x10 PNG image in-memory via PyMuPDF pixmap
    pix = fitz.Pixmap(fitz.csRGB, fitz.IRect(0, 0, 10, 10), False)
    pix.set_rect(pix.irect, (200, 200, 200))
    page.insert_image(fitz.Rect(20, 20, 180, 180), pixmap=pix)
    data = pdf.tobytes()
    pdf.close()
    return data


def test_analyze_requires_authentication():
    app = create_app(
        Settings(
            APP_ENV="test",
            APP_ACCESS_PASSWORD="test-password",
            SESSION_SECRET="test-session-secret-1234567890",
        )
    )
    with TestClient(app) as client:
        resp = client.post(
            "/api/documents/analyze",
            files={"file": ("sample.pdf", build_searchable_pdf(), "application/pdf")},
        )
        assert resp.status_code == 401


def test_analyze_docx_extracts_structure_tables_headers_footers():
    with make_client() as client:
        docx_bytes = build_sample_docx()
        resp = client.post(
            "/api/documents/analyze",
            files={
                "file": (
                    "lab_manual.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["format"] == "docx"
        assert data["is_searchable"] is True
        assert data["is_scanned"] is False
        assert data["metadata"]["title"] == "Lab Manual 1"
        assert len(data["headings"]) == 1
        assert data["headings"][0]["text"] == "Experiment 1: Binary Search"
        assert len(data["tables"]) == 1
        assert data["tables"][0]["rows"] == 2
        assert data["sections"][0]["header_text"] == "ABC Institute of Technology"
        assert data["sections"][0]["footer_text"] == "Page 1"
        protected = [b for b in data["blocks"] if b["is_protected"]]
        assert any("binary_search" in b["text"] for b in protected)


def test_analyze_searchable_pdf_extracts_pages_blocks_and_toc():
    with make_client() as client:
        pdf_bytes = build_searchable_pdf(pages=2)
        resp = client.post(
            "/api/documents/analyze",
            files={"file": ("report.pdf", pdf_bytes, "application/pdf")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["format"] == "pdf"
        assert data["page_count"] == 2
        assert data["is_searchable"] is True
        assert data["is_scanned"] is False
        assert len(data["blocks"]) >= 2
        assert data["blocks"][0]["bbox"] is not None
        assert len(data["headings"]) == 1


def test_analyze_scanned_pdf_is_detected_with_warning():
    with make_client() as client:
        scanned_bytes = build_scanned_pdf()
        resp = client.post(
            "/api/documents/analyze",
            files={"file": ("scan.pdf", scanned_bytes, "application/pdf")},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["is_scanned"] is True
        assert data["is_searchable"] is False
        assert data["scanned_pages"] == [1]
        assert len(data["warnings"]) >= 1


def test_reject_invalid_extension_signature_oversize_and_page_limit():
    with make_client() as client:
        # Invalid extension
        r1 = client.post(
            "/api/documents/analyze",
            files={"file": ("notes.txt", b"hello", "text/plain")},
        )
        assert r1.status_code == 400

        # Fake PDF signature
        r2 = client.post(
            "/api/documents/analyze",
            files={"file": ("fake.pdf", b"not-a-pdf", "application/pdf")},
        )
        assert r2.status_code == 400

        # Corrupt zip pretending to be docx
        bad_zip = io.BytesIO()
        with zipfile.ZipFile(bad_zip, "w") as zf:
            zf.writestr("hello.txt", "not a docx")
        r3 = client.post(
            "/api/documents/analyze",
            files={
                "file": (
                    "fake.docx",
                    bad_zip.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert r3.status_code == 400

        # Oversize (> 1 MB test limit)
        oversize_payload = b"%PDF-1.4\n" + b"0" * (1024 * 1024 + 10)
        r4 = client.post(
            "/api/documents/analyze",
            files={"file": ("big.pdf", oversize_payload, "application/pdf")},
        )
        assert r4.status_code == 413

        # Page limit (> 5 test limit)
        r5 = client.post(
            "/api/documents/analyze",
            files={"file": ("many.pdf", build_searchable_pdf(pages=6), "application/pdf")},
        )
        assert r5.status_code == 400
