"""Phase 8 security hardening and end-to-end API workflow tests."""

from __future__ import annotations

import base64
import hashlib
import io
import json
import zipfile

import fitz
from docx import Document
from fastapi.testclient import TestClient

from app.agents.planner import InstructionPlannerAgent
from app.api.routes.plans import get_planner_agent
from app.core.config import Settings
from app.main import create_app
from app.schemas.plan import EditOperation, FormattingOptions, GeminiPlanDraft


class E2EFakePlanner:
    def generate_plan_draft(self, user_prompt, analysis, model, timeout_seconds):
        if analysis.format == "docx":
            return GeminiPlanDraft(
                summary="Replace college name, fix spelling, and bold headings",
                operations=[
                    EditOperation(
                        operation_id="op-college",
                        operation_type="replace_text",
                        description="Replace college name",
                        target_scope="all",
                        old_text="Old College",
                        new_text="Verified Institute",
                    ),
                    EditOperation(
                        operation_id="op-heading",
                        operation_type="format_heading",
                        description="Make headings bold",
                        target_scope="headings",
                        formatting=FormattingOptions(bold=True),
                    ),
                ],
            )
        return GeminiPlanDraft(
            summary="Replace college name in PDF",
            operations=[
                EditOperation(
                    operation_id="op-pdf-college",
                    operation_type="replace_text",
                    description="Replace Old College",
                    target_scope="all",
                    old_text="Old College",
                    new_text="New College",
                )
            ],
        )


def make_client(tmp_path) -> tuple[TestClient, Settings]:
    cfg = Settings(
        APP_ENV="test",
        APP_ACCESS_PASSWORD="e2e-password",
        SESSION_SECRET="e2e-session-secret-key-1234567890",
        FRONTEND_ORIGIN="http://localhost:5173",
        DOCPILOT_TEMP_DIR=tmp_path / "tmp_e2e",
    )
    app = create_app(cfg)
    app.dependency_overrides[get_planner_agent] = lambda: InstructionPlannerAgent(
        settings=cfg,
        client=E2EFakePlanner(),
    )
    return TestClient(app), cfg


def test_security_boundaries_zip_bomb_path_traversal_and_csrf_origin(tmp_path):
    client, _ = make_client(tmp_path)
    with client:
        # Cross-origin POST blocked by Origin check
        csrf_resp = client.post(
            "/api/auth/login",
            headers={"Origin": "https://attacker.example.com"},
            json={"password": "e2e-password"},
        )
        assert csrf_resp.status_code == 403

        # Security headers present on responses
        health = client.get("/api/health")
        assert health.headers.get("x-content-type-options") == "nosniff"
        assert health.headers.get("x-frame-options") == "SAMEORIGIN"

        # Unauthenticated endpoints reject requests
        assert client.post("/api/plans/generate", json={}).status_code == 401

        assert client.post("/api/auth/login", json={"password": "e2e-password"}).status_code == 200

        # Crafted DOCX ZIP bomb (>100 MB uncompressed)
        bomb_buf = io.BytesIO()
        with zipfile.ZipFile(bomb_buf, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            zf.writestr("word/document.xml", "<w:document/>")
            zf.writestr("word/bomb.bin", b"A" * (105 * 1024 * 1024))
        bomb_resp = client.post(
            "/api/documents/analyze",
            files={
                "file": (
                    "../../evil.docx",
                    bomb_buf.getvalue(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert bomb_resp.status_code == 400
        assert "safety bounds" in bomb_resp.json()["detail"].lower()


def test_full_end_to_end_docx_and_pdf_workflow(tmp_path):
    client, cfg = make_client(tmp_path)
    doc = Document()
    doc.add_heading("Experiment 1: Stacks", level=1)
    doc.add_paragraph("Submitted to Old College.")
    p_code = doc.add_paragraph("print('Old College')")
    p_code.runs[0].font.name = "Consolas"
    orig_buf = io.BytesIO()
    doc.save(orig_buf)
    orig_docx = orig_buf.getvalue()
    orig_sha = hashlib.sha256(orig_docx).hexdigest()

    with client:
        assert client.post("/api/auth/login", json={"password": "e2e-password"}).status_code == 200

        # 1. Upload & analyze DOCX with path traversal filename sanitized
        ana_resp = client.post(
            "/api/documents/analyze",
            files={
                "file": (
                    "../../lab_manual.docx",
                    orig_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
        assert ana_resp.status_code == 200
        analysis = ana_resp.json()
        assert analysis["filename"] == "lab_manual.docx"

        # 2. Generate edit plan
        plan_resp = client.post(
            "/api/plans/generate",
            json={"prompt": "Replace Old College and bold headings", "analysis": analysis},
        )
        assert plan_resp.status_code == 200
        plan = plan_resp.json()
        approved_ids = [op["operation_id"] for op in plan["operations"]]

        # 3. Apply edits
        apply_resp = client.post(
            "/api/edits/apply",
            files={
                "file": (
                    "lab_manual.docx",
                    orig_docx,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={
                "plan_json": json.dumps(plan),
                "approved_operation_ids_json": json.dumps(approved_ids),
            },
        )
        assert apply_resp.status_code == 200
        rev1 = apply_resp.json()
        assert rev1["qa_report"]["passed"] is True
        assert rev1["qa_report"]["protected_sections_intact"] is True
        rev1_bytes = base64.b64decode(rev1["file_base64"])
        assert hashlib.sha256(orig_docx).hexdigest() == orig_sha

        # 4. Export as DOCX via download endpoint
        dl_docx = client.post(
            "/api/exports/download",
            files={
                "file": (
                    "lab_manual.docx",
                    rev1_bytes,
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
            data={"target_format": "docx"},
        )
        assert dl_docx.status_code == 200
        exported_doc = Document(io.BytesIO(dl_docx.content))
        assert "Verified Institute" in exported_doc.paragraphs[1].text
        assert "print('Old College')" in exported_doc.paragraphs[2].text

        # 5. Export as PDF if LibreOffice is available
        if cfg.detect_libreoffice_binary():
            dl_pdf = client.post(
                "/api/exports/download",
                files={
                    "file": (
                        "lab_manual.docx",
                        rev1_bytes,
                        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                    )
                },
                data={"target_format": "pdf"},
            )
            assert dl_pdf.status_code == 200
            assert dl_pdf.content.startswith(b"%PDF-")
            pdf = fitz.open(stream=dl_pdf.content, filetype="pdf")
            try:
                assert "Verified Institute" in pdf.load_page(0).get_text("text")
            finally:
                pdf.close()

        # 6. Searchable PDF workflow
        pdf_doc = fitz.open()
        page = pdf_doc.new_page()
        page.insert_text((72, 72), "Submitted to Old College.")
        pdf_bytes = pdf_doc.tobytes()
        pdf_doc.close()

        pdf_ana = client.post(
            "/api/documents/analyze",
            files={"file": ("report.pdf", pdf_bytes, "application/pdf")},
        ).json()
        pdf_plan = client.post(
            "/api/plans/generate",
            json={"prompt": "Replace Old College", "analysis": pdf_ana},
        ).json()
        pdf_apply = client.post(
            "/api/edits/apply",
            files={"file": ("report.pdf", pdf_bytes, "application/pdf")},
            data={
                "plan_json": json.dumps(pdf_plan),
                "approved_operation_ids_json": json.dumps(
                    [pdf_plan["operations"][0]["operation_id"]]
                ),
            },
        )
        assert pdf_apply.status_code == 200
        edited_pdf = fitz.open(
            stream=base64.b64decode(pdf_apply.json()["file_base64"]),
            filetype="pdf",
        )
        try:
            assert "New College" in edited_pdf.load_page(0).get_text("text")
        finally:
            edited_pdf.close()
