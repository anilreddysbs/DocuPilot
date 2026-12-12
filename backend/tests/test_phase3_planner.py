"""Phase 3 tests: Gemini planner config, Pydantic plan validation, conflicts, and mocking."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.agents.planner import InstructionPlannerAgent
from app.api.routes.plans import get_planner_agent
from app.core.config import Settings
from app.main import create_app
from app.schemas.document import DocumentAnalysis, TextBlock
from app.schemas.plan import EditOperation, FormattingOptions, GeminiPlanDraft
from app.services.plan_validator import validate_and_enrich_plan


def sample_analysis(fmt: str = "docx", is_scanned: bool = False) -> DocumentAnalysis:
    return DocumentAnalysis(
        document_id="doc-123",
        filename=f"lab_manual.{fmt}",
        format=fmt,  # type: ignore[arg-type]
        file_size_bytes=2048,
        sha256="abc123",
        page_count=2,
        is_searchable=not is_scanned,
        is_scanned=is_scanned,
        scanned_pages=[1] if is_scanned else [],
        headings=[
            TextBlock(
                block_id="doc-p-0",
                kind="heading",
                text="Experiment 1: Binary Search",
                heading_level=1,
                is_protected=False,
            )
        ],
        blocks=[
            TextBlock(
                block_id="doc-p-0",
                kind="heading",
                text="Experiment 1: Binary Search",
                heading_level=1,
                is_protected=False,
            ),
            TextBlock(
                block_id="doc-p-1",
                kind="paragraph",
                text=(
                    "College: Old Institute of Tech. "
                    "Student submitted Old Institute of Tech form."
                ),
                is_protected=False,
            ),
            TextBlock(
                block_id="doc-p-2",
                kind="paragraph",
                text="def solve():\n    return 'Old Institute of Tech'",
                is_protected=True,
                protection_reason="Code block",
            ),
        ],
        total_words=20,
        total_chars=120,
    )


class FakePlannerClient:
    def __init__(self, draft: GeminiPlanDraft) -> None:
        self._draft = draft

    def generate_plan_draft(self, user_prompt, analysis, model, timeout_seconds):
        return self._draft


def make_authed_client(settings: Settings | None = None, fake_draft: GeminiPlanDraft | None = None):
    cfg = settings or Settings(
        APP_ENV="test",
        APP_ACCESS_PASSWORD="test-password",
        SESSION_SECRET="test-session-secret-1234567890",
        GEMINI_API_KEY="",
        GEMINI_MODEL="gemini-4-hydrogen",
    )
    app = create_app(cfg)
    if fake_draft is not None:
        app.dependency_overrides[get_planner_agent] = lambda: InstructionPlannerAgent(
            settings=cfg,
            client=FakePlannerClient(fake_draft),
        )
    client = TestClient(app)
    assert client.post("/api/auth/login", json={"password": "test-password"}).status_code == 200
    return client


def test_missing_gemini_api_key_returns_clear_503():
    with make_authed_client() as client:
        resp = client.post(
            "/api/plans/generate",
            json={
                "prompt": "Replace Old Institute of Tech with New Institute of Tech",
                "analysis": sample_analysis().model_dump(),
            },
        )
        assert resp.status_code == 503
        assert "GEMINI_API_KEY" in resp.json()["detail"]


def test_multi_instruction_plan_validation_counts_matches_and_deduplicates():
    draft = GeminiPlanDraft(
        summary="Replace college name and bold headings.",
        operations=[
            EditOperation(
                operation_id="op-1",
                operation_type="replace_text",
                description="Replace college name",
                target_scope="all",
                old_text="Old Institute of Tech",
                new_text="New Institute of Tech",
                expected_matches=1,
            ),
            # Duplicate should be removed
            EditOperation(
                operation_id="op-dup",
                operation_type="replace_text",
                description="Duplicate replace",
                target_scope="all",
                old_text="Old Institute of Tech",
                new_text="New Institute of Tech",
            ),
            EditOperation(
                operation_id="op-2",
                operation_type="format_heading",
                description="Bold experiment headings",
                target_scope="headings",
                formatting=FormattingOptions(bold=True),
            ),
        ],
    )

    with make_authed_client(fake_draft=draft) as client:
        resp = client.post(
            "/api/plans/generate",
            json={
                "prompt": "Replace Old Institute of Tech and bold experiment headings",
                "analysis": sample_analysis().model_dump(),
            },
        )
        assert resp.status_code == 200
        plan = resp.json()
        assert plan["requires_approval"] is True
        assert plan["model_used"] == "gemini-4-hydrogen"
        # Duplicate dropped -> 2 operations remain
        assert len(plan["operations"]) == 2
        # Protected code block excluded from expected_matches (2 matches in doc-p-1 only)
        assert plan["operations"][0]["expected_matches"] == 2


def test_conflicting_replacements_and_pdf_docx_mismatch_are_flagged():
    draft = GeminiPlanDraft(
        summary="Conflicting plan on PDF",
        operations=[
            EditOperation(
                operation_id="op-1",
                operation_type="replace_text",
                description="Replace A with B",
                old_text="Old Institute of Tech",
                new_text="College B",
            ),
            EditOperation(
                operation_id="op-2",
                operation_type="replace_text",
                description="Replace A with C",
                old_text="Old Institute of Tech",
                new_text="College C",
            ),
            EditOperation(
                operation_id="op-3",
                operation_type="set_page_margins",
                description="Set 1 inch margins",
            ),
        ],
    )
    plan = validate_and_enrich_plan(
        draft=draft,
        analysis=sample_analysis(fmt="pdf", is_scanned=False),
        model_used="gemini-4-hydrogen",
    )
    assert len(plan.conflicts) == 1
    assert len(plan.unsupported_operations) == 1
    assert "DOCX" in plan.unsupported_operations[0].reason
    assert plan.operations[1].ambiguous is True


def test_invalid_operation_type_rejected_by_pydantic():
    with make_authed_client() as client:
        resp = client.post(
            "/api/plans/generate",
            json={
                "prompt": "Run python script",
                "analysis": sample_analysis().model_dump(),
            },
        )
        # Missing API key returns 503; now verify GeminiPlanDraft rejects unknown ops
        assert resp.status_code == 503

    import pytest
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        GeminiPlanDraft.model_validate(
            {
                "summary": "Bad",
                "operations": [
                    {
                        "operation_id": "bad-1",
                        "operation_type": "execute_shell",
                        "description": "rm -rf",
                    }
                ],
            }
        )
