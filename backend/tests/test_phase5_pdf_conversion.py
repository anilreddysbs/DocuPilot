"""Phase 5 tests: PDF bounding-box editing, page ops, LibreOffice DOCX->PDF, and pdf2docx."""

from __future__ import annotations

import base64
import hashlib
import io
import json

import fitz
import pytest
from docx import Document
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.plan import EditOperation, EditPlan
from app.services.pdf_editor import apply_pdf_operations


def build_searchable_pdf_for_edits() -> bytes:
    pdf = fitz.open()
    p1 = pdf.new_page()
    p1.insert_text((72, 72), "Lab Manual Title: ABC College")
    p1.insert_text((72, 110), "def code_block():\n    return 'ABC College'")
    p1.insert_text((72, 145), "Footer: ABC College")
    p2 = pdf.new_page()
    p2.insert_text((72, 72), "Experiment 2: Data Structures")
    p3 = pdf.new_page()
    p3.insert_text((72, 72), "Appendix Notes")
    data = pdf.tobytes()
    pdf.close()
    return data


def build_docx_for_conversion() -> bytes:
    doc = Document()
    doc.add_heading("DocuPilot Conversion Test", level=1)
    doc.add_paragraph("Verified DOCX to PDF conversion via LibreOffice headless.")
    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_authed_client(tmp_path) -> tuple[TestClient, Settings]:
    settings = Settings(
        APP_ENV="test",
        APP_ACCESS_PASSWORD="test-password",
        SESSION_SECRET="test-session-secret-1234567890",
        DOCPILOT_TEMP_DIR=tmp_path / "docupilot_tmp",
    )
    app = create_app(settings)
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"password": "test-password"}).status_code == 200
    return client, settings


def test_pdf_safe_replacement_and_page_operations(tmp_path):
    orig_pdf = build_searchable_pdf_for_edits()
    orig_sha = hashlib.sha256(orig_pdf).hexdigest()

    plan = EditPlan(
        plan_id="pdf-plan-1",
        document_id="pdf-doc-1",
        document_format="pdf",
        source_sha256=hashlib.sha256(orig_pdf).hexdigest(),
        summary="Replace ABC College with XYZ College and remove page 3",
        operations=[
            EditOperation(
                operation_id="op-1",
                operation_type="replace_text",
                description="Replace ABC College with XYZ College",
                target_scope="all",
                old_text="ABC College",
                new_text="XYZ College",
                protect_code_and_outputs=True,
            ),
            EditOperation(
                operation_id="op-2",
                operation_type="pdf_remove_pages",
                description="Remove page 3",
                target_scope="page",
                page_numbers=[3],
            ),
        ],
        protected_sections_note="Code protected.",
        model_used="gemini-4-hydrogen",
    )

    client, _ = make_authed_client(tmp_path)
    with client:
        resp = client.post(
            "/api/edits/apply",
            files={"file": ("manual.pdf", orig_pdf, "application/pdf")},
            data={
                "plan_json": plan.model_dump_json(),
                "approved_operation_ids_json": json.dumps(["op-1", "op-2"]),
            },
        )
        assert resp.status_code == 200
        payload = resp.json()

    assert hashlib.sha256(orig_pdf).hexdigest() == orig_sha
    assert payload["qa_report"]["passed"] is True
    assert payload["qa_report"]["operations_applied"] == 2

    rev_pdf_bytes = base64.b64decode(payload["file_base64"])
    rev_pdf = fitz.open(stream=rev_pdf_bytes, filetype="pdf")
    try:
        assert rev_pdf.page_count == 2
        p1_text = rev_pdf.load_page(0).get_text("text")
        assert "XYZ College" in p1_text
        # Protected code block kept original string
        assert "return 'ABC College'" in p1_text
    finally:
        rev_pdf.close()


def test_pdf_overflowing_replacement_is_rejected(tmp_path):
    orig_pdf = build_searchable_pdf_for_edits()
    plan = EditPlan(
        plan_id="pdf-overflow",
        document_id="pdf-doc-1",
        document_format="pdf",
        source_sha256=hashlib.sha256(orig_pdf).hexdigest(),
        summary="Overflow test",
        operations=[
            EditOperation(
                operation_id="op-overflow",
                operation_type="replace_text",
                description="Replace short text with huge string",
                target_scope="all",
                old_text="ABC College",
                new_text="Very Long Replacement University Name That Will Overflow Page Bounds",
            )
        ],
        protected_sections_note="Code protected.",
        model_used="gemini-4-hydrogen",
    )

    client, _ = make_authed_client(tmp_path)
    with client:
        resp = client.post(
            "/api/edits/apply",
            files={"file": ("manual.pdf", orig_pdf, "application/pdf")},
            data={
                "plan_json": plan.model_dump_json(),
                "approved_operation_ids_json": json.dumps(["op-overflow"]),
            },
        )
        assert resp.status_code == 422
        assert "overflow" in resp.json()["detail"].lower()


def test_libreoffice_docx_to_pdf_conversion_and_temp_cleanup(tmp_path):
    client, settings = make_authed_client(tmp_path)
    if settings.detect_libreoffice_binary() is None:
        pytest.skip("LibreOffice soffice not installed in this environment.")

    docx_bytes = build_docx_for_conversion()
    with client:
        resp = client.post(
            "/api/exports/convert",
            files={
                "file": (
                    "lab_report.docx",
                    docx_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"target_format": "pdf"},
        )
        assert resp.status_code == 200
        data = resp.json()

    assert data["export"]["target_format"] == "pdf"
    assert data["export"]["filename"] == "lab_report.pdf"
    assert data["export"]["is_approximate"] is True
    pdf_bytes = base64.b64decode(data["file_base64"])
    assert pdf_bytes.startswith(b"%PDF-")

    pdf = fitz.open(stream=pdf_bytes, filetype="pdf")
    try:
        assert pdf.page_count >= 1
        assert "DocuPilot Conversion Test" in pdf.load_page(0).get_text("text")
    finally:
        pdf.close()

    # Temp workspace cleaned up completely (ignore reusable _lo_profile if created)
    remaining = (
        [
            p
            for p in settings.docupilot_temp_dir.iterdir()
            if p.name != "_lo_profile"
        ]
        if settings.docupilot_temp_dir.exists()
        else []
    )
    assert remaining == []


def test_pdf_to_docx_conversion_endpoint(tmp_path):
    pytest.importorskip("pdf2docx")
    client, settings = make_authed_client(tmp_path)
    pdf_bytes = build_searchable_pdf_for_edits()

    with client:
        resp = client.post(
            "/api/exports/convert",
            files={"file": ("manual.pdf", pdf_bytes, "application/pdf")},
            data={"target_format": "docx"},
        )
        assert resp.status_code == 200
        data = resp.json()

    assert data["export"]["target_format"] == "docx"
    assert data["export"]["is_approximate"] is True
    assert len(data["export"]["warnings"]) >= 1
    docx_bytes = base64.b64decode(data["file_base64"])
    doc = Document(io.BytesIO(docx_bytes))
    full_text = "\n".join(p.text for p in doc.paragraphs)
    assert "Experiment 2" in full_text

    remaining = (
        list(settings.docupilot_temp_dir.iterdir())
        if settings.docupilot_temp_dir.exists()
        else []
    )
    assert remaining == []



def test_scanned_pdf_still_allows_safe_page_operations():
    pdf = fitz.open()
    pdf.new_page()
    pdf.new_page()
    scanned_bytes = pdf.tobytes()
    pdf.close()

    plan = EditOperation(
        operation_id="remove-scanned-page",
        operation_type="pdf_remove_pages",
        description="Remove blank scanned page",
        target_scope="page",
        page_numbers=[2],
    )
    revised_bytes, outcomes = apply_pdf_operations(scanned_bytes, [plan])

    assert outcomes[0].status == "applied"
    revised = fitz.open(stream=revised_bytes, filetype="pdf")
    try:
        assert revised.page_count == 1
    finally:
        revised.close()




def test_pdf_block_target_rejects_zero_based_page_number():
    original = build_searchable_pdf_for_edits()
    operation = EditOperation(
        operation_id="op-invalid-page",
        operation_type="replace_text",
        description="Reject invalid zero page",
        target_scope="block",
        target_block_id="pdf-p0-b0",
        old_text="ABC College",
        new_text="XYZ College",
    )
    revised, outcomes = apply_pdf_operations(original, [operation])
    assert outcomes[0].status == "failed"
    assert "page 0 is invalid" in outcomes[0].message
    document = fitz.open(stream=revised, filetype="pdf")
    try:
        assert "ABC College" in document.load_page(0).get_text("text")
        assert "XYZ College" not in document.load_page(0).get_text("text")
    finally:
        document.close()


def test_multiple_pdf_block_edits_use_original_block_positions():
    original = build_searchable_pdf_for_edits()
    operations = [
        EditOperation(
            operation_id="op-title",
            operation_type="replace_text",
            description="Update title block",
            target_scope="block",
            target_block_id="pdf-p1-b0",
            old_text="ABC College",
            new_text="XYZ College",
            protect_code_and_outputs=True,
        ),
        EditOperation(
            operation_id="op-footer",
            operation_type="replace_text",
            description="Update footer block",
            target_scope="block",
            target_block_id="pdf-p1-b2",
            old_text="ABC College",
            new_text="Footer Updated",
            protect_code_and_outputs=True,
        ),
    ]
    revised, outcomes = apply_pdf_operations(original, operations)
    assert [item.status for item in outcomes] == ["applied", "applied"]
    document = fitz.open(stream=revised, filetype="pdf")
    try:
        text = document.load_page(0).get_text("text")
        assert "XYZ College" in text
        assert "Footer Updated" in text
        assert "return 'ABC College'" in text
    finally:
        document.close()

def test_pdf_block_scoped_replacement_does_not_touch_other_blocks(tmp_path):
    original = build_searchable_pdf_for_edits()
    plan = EditPlan(
        plan_id="pdf-block-plan",
        document_id="pdf-doc-1",
        document_format="pdf",
        source_sha256=hashlib.sha256(original).hexdigest(),
        summary="Update only the title block",
        operations=[
            EditOperation(
                operation_id="op-title",
                operation_type="replace_text",
                description="Replace title text",
                target_scope="block",
                target_block_id="pdf-p1-b0",
                old_text="ABC College",
                new_text="XYZ College",
                protect_code_and_outputs=True,
            )
        ],
        protected_sections_note="Code protected.",
        model_used="test-model",
    )

    client, _ = make_authed_client(tmp_path)
    with client:
        response = client.post(
            "/api/edits/apply",
            files={"file": ("manual.pdf", original, "application/pdf")},
            data={
                "plan_json": plan.model_dump_json(),
                "approved_operation_ids_json": json.dumps(["op-title"]),
            },
        )

    assert response.status_code == 200
    revised = fitz.open(stream=base64.b64decode(response.json()["file_base64"]), filetype="pdf")
    try:
        text = revised.load_page(0).get_text("text")
        assert "XYZ College" in text
        assert "return 'ABC College'" in text
        assert "Footer: ABC College" in text
    finally:
        revised.close()
