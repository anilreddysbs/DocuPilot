"""Phase 4 tests: run-preserving DOCX editing, formatting, QA verification, and integrity."""

from __future__ import annotations

import base64
import hashlib
import io
import json

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Inches, Pt
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.schemas.plan import EditOperation, EditPlan, FormattingOptions, MarginOptions


def build_complex_lab_docx() -> bytes:
    """Create a synthetic lab manual DOCX with multi-runs, tables, headers/footers, and code."""
    doc = Document()
    section = doc.sections[0]
    section.header.paragraphs[0].text = "Old Institute of Technology - Lab Manual"
    section.footer.paragraphs[0].text = "Department of CSE | Old Institute of Technology"

    h1 = doc.add_heading("Experiment 1: Sorting Algorithms", level=1)
    assert h1.text

    # Split "Old Institute of Technology" across 3 differently formatted runs
    p_multi = doc.add_paragraph()
    r1 = p_multi.add_run("College: Old ")
    r1.bold = True
    r1.font.name = "Calibri"
    r1.font.size = Pt(12)
    r2 = p_multi.add_run("Institute of ")
    r2.italic = True
    p_multi.add_run("Technology (CSE)")

    # Grammar/spelling test paragraph
    doc.add_paragraph("Aim: Implemnt quick sort algoritm in Python.")

    # Protected code block containing the old college name string (must NOT be modified!)
    p_code = doc.add_paragraph("def banner():\n    print('Old Institute of Technology')")
    p_code.runs[0].font.name = "Consolas"

    # Table
    table = doc.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "College"
    table.cell(0, 1).text = "Old Institute of Technology"
    table.cell(1, 0).text = "Status"
    table.cell(1, 1).text = "Pending"

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()


def make_authed_client() -> TestClient:
    app = create_app(
        Settings(
            APP_ENV="test",
            APP_ACCESS_PASSWORD="test-password",
            SESSION_SECRET="test-session-secret-1234567890",
        )
    )
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"password": "test-password"}).status_code == 200
    return client


def test_docx_multi_run_table_header_footer_formatting_and_code_protection():
    orig_bytes = build_complex_lab_docx()
    orig_sha = hashlib.sha256(orig_bytes).hexdigest()

    plan = EditPlan(
        plan_id="plan-1",
        document_id="doc-1",
        document_format="docx",
        source_sha256=hashlib.sha256(orig_bytes).hexdigest(),
        summary="Update college name, fix spelling, update table cell, bold headings, set margins",
        operations=[
            EditOperation(
                operation_id="op-replace",
                operation_type="replace_text",
                description="Replace college name across document",
                target_scope="all",
                old_text="Old Institute of Technology",
                new_text="National Engineering College",
                protect_code_and_outputs=True,
            ),
            EditOperation(
                operation_id="op-spell",
                operation_type="fix_grammar_spelling",
                description="Fix spelling in Aim paragraph",
                target_scope="body",
                old_text="Implemnt quick sort algoritm",
                new_text="Implement quick sort algorithm",
            ),
            EditOperation(
                operation_id="op-cell",
                operation_type="edit_table_cell",
                description="Mark status as Verified",
                target_scope="tables",
                table_index=0,
                row_index=1,
                col_index=1,
                new_text="Verified",
            ),
            EditOperation(
                operation_id="op-heading",
                operation_type="format_heading",
                description="Bold and center headings at 14pt",
                target_scope="headings",
                formatting=FormattingOptions(
                    bold=True,
                    font_size_pt=14.0,
                    alignment="center",
                ),
            ),
            EditOperation(
                operation_id="op-protected-code",
                operation_type="replace_text",
                description="Attempt to replace protected code text",
                target_scope="block",
                target_block_id="doc-p-3",
                old_text="Old Institute of Technology",
                new_text="Should Not Change",
                protect_code_and_outputs=True,
            ),
            EditOperation(
                operation_id="op-margins",
                operation_type="set_page_margins",
                description="Set 1.0 inch margins",
                page_margins=MarginOptions(top_in=1.0, bottom_in=1.0, left_in=1.0, right_in=1.0),
            ),
        ],
        protected_sections_note="Code remains protected.",
        model_used="gemini-4-hydrogen",
    )

    approved_ids = [op.operation_id for op in plan.operations]

    with make_authed_client() as client:
        resp = client.post(
            "/api/edits/apply",
            files={
                "file": (
                    "lab_manual.docx",
                    orig_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={
                "plan_json": plan.model_dump_json(),
                "approved_operation_ids_json": json.dumps(approved_ids),
            },
        )
        assert resp.status_code == 200
        payload = resp.json()

    # Original bytes untouched
    assert hashlib.sha256(orig_bytes).hexdigest() == orig_sha
    assert payload["qa_report"]["passed"] is True
    assert payload["qa_report"]["protected_sections_intact"] is True
    assert payload["qa_report"]["operations_applied"] == 5
    assert payload["qa_report"]["operations_skipped"] == 1
    assert payload["qa_report"]["original_sha256"] == orig_sha
    assert payload["qa_report"]["revised_sha256"] != orig_sha

    # Re-open actual modified DOCX and verify every mutation + preservation
    revised_bytes = base64.b64decode(payload["file_base64"])
    rev_doc = Document(io.BytesIO(revised_bytes))

    # Header & footer updated
    assert "National Engineering College" in rev_doc.sections[0].header.paragraphs[0].text
    assert "National Engineering College" in rev_doc.sections[0].footer.paragraphs[0].text

    # Multi-run paragraph updated AND first run bold/font preserved!
    multi_para = rev_doc.paragraphs[1]
    assert multi_para.text == "College: National Engineering College (CSE)"
    assert multi_para.runs[0].bold is True
    assert multi_para.runs[0].font.name == "Calibri"

    # Spelling fix applied
    assert "Implement quick sort algorithm" in rev_doc.paragraphs[2].text

    # Protected code block remained untouched!
    assert "print('Old Institute of Technology')" in rev_doc.paragraphs[3].text

    # Table updated
    assert rev_doc.tables[0].cell(0, 1).text == "National Engineering College"
    assert rev_doc.tables[0].cell(1, 1).text == "Verified"

    # Heading formatting applied
    heading_para = rev_doc.paragraphs[0]
    assert heading_para.alignment == WD_ALIGN_PARAGRAPH.CENTER
    assert heading_para.runs[0].bold is True
    assert heading_para.runs[0].font.size == Pt(14.0)

    # Page margins applied
    assert round(rev_doc.sections[0].top_margin / Inches(1), 2) == 1.0


def test_apply_edits_requires_at_least_one_approved_operation():
    orig_bytes = build_complex_lab_docx()
    plan = EditPlan(
        plan_id="plan-empty",
        document_id="doc-1",
        document_format="docx",
        source_sha256=hashlib.sha256(orig_bytes).hexdigest(),
        summary="Test",
        operations=[
            EditOperation(
                operation_id="op-1",
                operation_type="replace_text",
                description="Replace",
                old_text="Old",
                new_text="New",
            )
        ],
        protected_sections_note="Protected.",
        model_used="gemini-4-hydrogen",
    )

    with make_authed_client() as client:
        resp = client.post(
            "/api/edits/apply",
            files={
                "file": (
                    "lab_manual.docx",
                    orig_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={
                "plan_json": plan.model_dump_json(),
                "approved_operation_ids_json": json.dumps([]),
            },
        )
        assert resp.status_code == 400
        assert "Approval is required" in resp.json()["detail"]



def test_stale_edit_plan_is_rejected_for_a_different_document_revision():
    original_bytes = build_complex_lab_docx()
    other_doc = Document(io.BytesIO(original_bytes))
    other_doc.add_paragraph("A newer revision")
    other_buffer = io.BytesIO()
    other_doc.save(other_buffer)
    newer_bytes = other_buffer.getvalue()

    plan = EditPlan(
        plan_id="stale-plan",
        document_id="doc-1",
        document_format="docx",
        source_sha256=hashlib.sha256(original_bytes).hexdigest(),
        summary="Update a heading",
        operations=[
            EditOperation(
                operation_id="op-1",
                operation_type="replace_text",
                description="Replace a word",
                old_text="Sorting",
                new_text="Ordering",
            )
        ],
        protected_sections_note="Protected.",
        model_used="test-model",
    )

    with make_authed_client() as client:
        response = client.post(
            "/api/edits/apply",
            files={
                "file": (
                    "lab_manual.docx",
                    newer_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={
                "plan_json": plan.model_dump_json(),
                "approved_operation_ids_json": json.dumps(["op-1"]),
            },
        )

    assert response.status_code == 409
    assert "different document revision" in response.json()["detail"]



def test_header_footer_replacement_clears_stale_extra_paragraphs():
    doc = Document()
    section = doc.sections[0]
    section.header.paragraphs[0].text = "Old Header"
    section.header.add_paragraph("Old Header continuation")
    section.footer.paragraphs[0].text = "Old Footer"
    section.footer.add_paragraph("Old Footer continuation")
    buffer = io.BytesIO()
    doc.save(buffer)
    original = buffer.getvalue()

    plan = EditPlan(
        plan_id="header-footer-plan",
        document_id="header-footer-doc",
        document_format="docx",
        source_sha256=hashlib.sha256(original).hexdigest(),
        summary="Replace header and footer",
        operations=[
            EditOperation(
                operation_id="header",
                operation_type="edit_header_footer",
                description="Replace header content",
                target_scope="headers",
                new_text="New Header",
            ),
            EditOperation(
                operation_id="footer",
                operation_type="edit_header_footer",
                description="Replace footer content",
                target_scope="footers",
                new_text="New Footer",
            ),
        ],
        protected_sections_note="Protected.",
        model_used="test-model",
    )

    with make_authed_client() as client:
        response = client.post(
            "/api/edits/apply",
            files={
                "file": (
                    "manual.docx",
                    original,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={
                "plan_json": plan.model_dump_json(),
                "approved_operation_ids_json": json.dumps(["header", "footer"]),
            },
        )

    assert response.status_code == 200
    revised = Document(io.BytesIO(base64.b64decode(response.json()["file_base64"])))
    header_text = "\\n".join(p.text for p in revised.sections[0].header.paragraphs)
    footer_text = "\\n".join(p.text for p in revised.sections[0].footer.paragraphs)
    assert "New Header" in header_text
    assert "Old Header continuation" not in header_text
    assert "New Footer" in footer_text
    assert "Old Footer continuation" not in footer_text
