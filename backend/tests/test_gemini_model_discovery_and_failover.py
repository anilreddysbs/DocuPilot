"""Comprehensive tests for Gemini model discovery, caching, failover, and AI status APIs."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from pydantic import ValidationError

from app.agents.planner import (
    InstructionPlannerAgent,
    MalformedPlanOutputError,
    _validate_gemini_plan_payload,
)
from app.api.routes.plans import get_planner_agent
from app.core.config import Settings
from app.main import create_app
from app.schemas.document import DocumentAnalysis, TextBlock
from app.schemas.plan import EditOperation, GeminiPlanDraft
from app.services.gemini_model_registry import GeminiModelRegistry


def sample_analysis() -> DocumentAnalysis:
    return DocumentAnalysis(
        document_id="doc-ai-test",
        filename="lab_manual.docx",
        format="docx",
        file_size_bytes=1024,
        sha256="a" * 64,
        page_count=1,
        is_searchable=True,
        is_scanned=False,
        scanned_pages=[],
        blocks=[
            TextBlock(
                block_id="doc-p-0",
                kind="paragraph",
                text="College: Old Institute of Tech.",
                is_protected=False,
            )
        ],
        total_words=5,
        total_chars=30,
    )


def make_sdk_model(
    name: str,
    actions: list[str] | None = None,
    display_name: str = "",
    description: str = "",
    input_limit: int = 1_000_000,
    output_limit: int = 65_536,
) -> SimpleNamespace:
    return SimpleNamespace(
        name=name,
        display_name=display_name or name.removeprefix("models/"),
        description=description,
        supported_actions=actions if actions is not None else ["generateContent", "countTokens"],
        input_token_limit=input_limit,
        output_token_limit=output_limit,
    )


class PaginatedMockDiscoveryClient:
    """Simulates multi-page google-genai client.models.list() Pager iteration."""

    def __init__(self, pages: list[list[SimpleNamespace]], fail_next: bool = False) -> None:
        self.pages = pages
        self.calls = 0
        self.fail_next = fail_next

    def list_models(self):
        self.calls += 1
        if self.fail_next:
            raise RuntimeError("503 temporary discovery failure")
        for page in self.pages:
            yield from page


class FakeApiError(Exception):
    def __init__(self, code: int, message: str, status: str = "") -> None:
        self.code = code
        self.status = status
        self.message = message
        super().__init__(f"{code} {status}: {message}")


class ScriptedPlannerClient:
    """Scripts per-call behavior (exceptions or valid GeminiPlanDraft) by model sequence."""

    def __init__(self, handlers: dict[str, list[object]]) -> None:
        self.handlers = handlers
        self.invocations: list[str] = []

    def generate_plan_draft(self, user_prompt, analysis, model, timeout_seconds):
        self.invocations.append(model)
        queue = self.handlers.get(model, [])
        if not queue:
            raise FakeApiError(503, f"No scripted response for {model}", "UNAVAILABLE")
        outcome = queue.pop(0) if len(queue) > 1 else queue[0]
        if isinstance(outcome, Exception):
            raise outcome
        return outcome


def valid_draft(summary: str = "Replace college name") -> GeminiPlanDraft:
    return GeminiPlanDraft(
        summary=summary,
        operations=[
            EditOperation(
                operation_id="op-1",
                operation_type="replace_text",
                description="Replace Old Institute of Tech",
                target_scope="all",
                old_text="Old Institute of Tech",
                new_text="New Engineering Institute",
            )
        ],
    )


def make_settings(**overrides) -> Settings:
    defaults = {
        "APP_ENV": "test",
        "APP_ACCESS_PASSWORD": "test-password",
        "SESSION_SECRET": "test-session-secret-1234567890",
        "GEMINI_API_KEY": "AIza-fake-test-key-never-expose",
        "GEMINI_MODEL": "gemini-3.8-flash",
        "GEMINI_FALLBACK_MODELS": "gemini-3.6-flash,gemini-3.1-flash-lite",
        "GEMINI_ALLOWED_MODELS": "gemini-3.8-flash,gemini-3.6-flash,gemini-3.1-flash-lite",
        "GEMINI_MODEL_CACHE_TTL_SECONDS": 21600,
        "GEMINI_AUTO_FALLBACK": True,
        "GEMINI_ALLOW_PREVIEW_MODELS": False,
    }
    defaults.update(overrides)
    return Settings(**defaults)


def default_mock_pages() -> list[list[SimpleNamespace]]:
    return [
        [
            make_sdk_model("models/text-embedding-004", ["embedContent"]),
            make_sdk_model("models/imagen-3.0-generate-002", ["predict"]),
            make_sdk_model("models/gemini-2.5-pro", ["generateContent"]),  # Not in allowlist
            make_sdk_model("models/gemini-3.8-flash-preview", ["generateContent"]),  # Preview
            make_sdk_model("models/gemini-3.6-flash", ["generateContent"]),
        ],
        [
            make_sdk_model("models/gemini-3.1-flash-lite", ["generateContent"]),
            make_sdk_model("models/gemini-3.8-flash", ["generateContent"]),
            make_sdk_model(
                "models/gemini-3.8-flash-tts",
                ["generateContent"],
                description="Text-to-speech audio model",
            ),
            make_sdk_model(
                "models/gemini-legacy-deprecated",
                ["generateContent"],
                description="Deprecated experimental model",
            ),
        ],
    ]


def test_discovery_pagination_filtering_allowlist_and_ranking():
    cfg = make_settings()
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)

    models = registry.get_eligible_models()
    ids = [m.model_id for m in models]

    # Intersected with allowlist, excluded disallowed/preview, ranked primary first
    assert ids == ["gemini-3.8-flash", "gemini-3.6-flash", "gemini-3.1-flash-lite"]
    assert models[0].is_primary is True
    assert models[0].raw_name == "models/gemini-3.8-flash"
    assert models[0].supports_generate_content is True
    assert discovery.calls == 1

    # Second call uses 6-hour cache (no extra API call)
    cached = registry.get_eligible_models()
    assert [m.model_id for m in cached] == ids
    assert discovery.calls == 1

    # Explicit refresh queries API again
    refreshed = registry.get_eligible_models(force_refresh=True)
    assert [m.model_id for m in refreshed] == ids
    assert discovery.calls == 2


def test_discovery_excludes_model_without_generate_content_and_respects_fallback_order():
    cfg = make_settings()
    pages = [
        [
            make_sdk_model("models/gemini-3.8-flash", ["countTokens"]),  # Missing generateContent
            make_sdk_model("models/gemini-3.1-flash-lite", ["generateContent"]),
            make_sdk_model("models/gemini-3.6-flash", ["generateContent"]),
        ]
    ]
    discovery = PaginatedMockDiscoveryClient(pages)
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)
    assert registry.get_candidate_model_ids() == ["gemini-3.6-flash", "gemini-3.1-flash-lite"]


def test_primary_503_bounded_retry_then_successful_fallback():
    cfg = make_settings()
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)
    planner_client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [
                FakeApiError(503, "Model overloaded", "UNAVAILABLE"),
                FakeApiError(503, "Model overloaded", "UNAVAILABLE"),
            ],
            "gemini-3.6-flash": [valid_draft("Fallback succeeded")],
        }
    )
    agent = InstructionPlannerAgent(settings=cfg, client=planner_client, registry=registry)
    plan = agent.create_plan("Replace Old Institute of Tech", sample_analysis())

    assert planner_client.invocations == [
        "gemini-3.8-flash",
        "gemini-3.8-flash",
        "gemini-3.6-flash",
    ]
    assert plan.model_used == "gemini-3.6-flash"
    assert plan.execution_info is not None
    assert plan.execution_info.selected_model == "gemini-3.8-flash"
    assert plan.execution_info.actual_model_used == "gemini-3.6-flash"
    assert plan.execution_info.fallback_occurred is True
    assert plan.execution_info.attempts == 3
    assert "switched to another approved model" in (plan.execution_info.status_notice or "")


def test_primary_404_refreshes_cache_marks_unavailable_and_falls_back():
    cfg = make_settings()
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)
    planner_client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [FakeApiError(404, "Model not found", "NOT_FOUND")],
            "gemini-3.6-flash": [valid_draft("Recovered from 404")],
        }
    )
    agent = InstructionPlannerAgent(settings=cfg, client=planner_client, registry=registry)
    plan = agent.create_plan("Replace college", sample_analysis())

    assert plan.model_used == "gemini-3.6-flash"
    assert discovery.calls == 2  # initial + 404 refresh
    # Subsequent candidate list excludes 404-marked primary
    assert "gemini-3.8-flash" not in registry.get_candidate_model_ids()


def test_model_specific_429_falls_back_while_project_quota_429_stops(monkeypatch):
    cfg = make_settings()
    now = [100.0]
    monkeypatch.setattr("app.services.gemini_model_registry.time.monotonic", lambda: now[0])
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)

    # Model-specific 429 -> fallback succeeds
    model_429_client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [
                FakeApiError(429, "Per model RPM rate limit exceeded", "RESOURCE_EXHAUSTED")
            ],
            "gemini-3.6-flash": [valid_draft("Model 429 fallback")],
        }
    )
    agent = InstructionPlannerAgent(settings=cfg, client=model_429_client, registry=registry)
    plan = agent.create_plan("Replace college", sample_analysis())
    assert plan.model_used == "gemini-3.6-flash"
    assert registry.get_candidate_model_ids() == ["gemini-3.6-flash", "gemini-3.1-flash-lite"]
    now[0] += 61
    assert registry.get_candidate_model_ids()[0] == "gemini-3.8-flash"

    # Project-wide 429 -> stops immediately without fallback
    proj_429_client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [
                FakeApiError(
                    429,
                    "Quota exceeded for project free_tier_requests; check billing",
                    "RESOURCE_EXHAUSTED",
                )
            ],
            "gemini-3.6-flash": [valid_draft()],
        }
    )
    agent2 = InstructionPlannerAgent(
        settings=cfg,
        client=proj_429_client,
        registry=GeminiModelRegistry(settings=cfg, discovery_client=discovery),
    )
    import pytest
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        agent2.create_plan("Replace college", sample_analysis())
    assert exc_info.value.status_code == 429
    assert proj_429_client.invocations == ["gemini-3.8-flash"]


def test_invalid_api_key_stops_without_fallback():
    cfg = make_settings()
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)
    client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [FakeApiError(401, "API_KEY_INVALID", "UNAUTHENTICATED")],
            "gemini-3.6-flash": [valid_draft()],
        }
    )
    agent = InstructionPlannerAgent(settings=cfg, client=client, registry=registry)

    import pytest
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        agent.create_plan("Replace college", sample_analysis())
    assert exc_info.value.status_code == 401
    assert client.invocations == ["gemini-3.8-flash"]


def test_schema_incompatible_400_skips_candidate_while_invalid_request_stops():
    cfg = make_settings()
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)

    schema_client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [
                FakeApiError(
                    400,
                    "response_schema is not supported for this model",
                    "INVALID_ARGUMENT",
                )
            ],
            "gemini-3.6-flash": [valid_draft("Compatible schema model")],
        }
    )
    agent = InstructionPlannerAgent(settings=cfg, client=schema_client, registry=registry)
    plan = agent.create_plan("Replace college", sample_analysis())
    assert plan.model_used == "gemini-3.6-flash"

    # Generic 400 invalid argument stops immediately
    bad_req_client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [FakeApiError(400, "Malformed contents", "INVALID_ARGUMENT")],
            "gemini-3.6-flash": [valid_draft()],
        }
    )
    agent2 = InstructionPlannerAgent(
        settings=cfg,
        client=bad_req_client,
        registry=GeminiModelRegistry(settings=cfg, discovery_client=discovery),
    )
    import pytest
    from fastapi import HTTPException

    with pytest.raises(HTTPException) as exc_info:
        agent2.create_plan("Replace college", sample_analysis())
    assert exc_info.value.status_code == 400
    assert bad_req_client.invocations == ["gemini-3.8-flash"]


def test_all_candidates_unavailable_malformed_json_and_pydantic_validation_failure():
    cfg = make_settings()
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)

    all_down = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [FakeApiError(503, "down"), FakeApiError(503, "down")],
            "gemini-3.6-flash": [FakeApiError(503, "down"), FakeApiError(503, "down")],
            "gemini-3.1-flash-lite": [FakeApiError(503, "down"), FakeApiError(503, "down")],
        }
    )
    import pytest
    from fastapi import HTTPException

    agent = InstructionPlannerAgent(settings=cfg, client=all_down, registry=registry)
    with pytest.raises(HTTPException) as exc_info:
        agent.create_plan("Replace college", sample_analysis())
    assert exc_info.value.status_code == 503

    # Malformed JSON / Pydantic output rejected cleanly without partial plan
    malformed_client = ScriptedPlannerClient(
        {"gemini-3.8-flash": [MalformedPlanOutputError("Invalid JSON")]}
    )
    agent_malformed = InstructionPlannerAgent(
        settings=cfg,
        client=malformed_client,
        registry=GeminiModelRegistry(settings=cfg, discovery_client=discovery),
    )
    with pytest.raises(HTTPException) as exc_mal:
        agent_malformed.create_plan("Replace college", sample_analysis())
    assert exc_mal.value.status_code == 502

    # Direct Pydantic validation failure on GeminiPlanDraft
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        GeminiPlanDraft.model_validate(
            {
                "summary": "Unsafe",
                "operations": [
                    {
                        "operation_id": "op-x",
                        "operation_type": "run_python_script",
                        "description": "Invalid",
                    }
                ],
            }
        )


def test_ai_status_refresh_models_endpoints_auth_and_no_secret_exposure():
    cfg = make_settings()
    app = create_app(cfg)
    discovery = PaginatedMockDiscoveryClient(default_mock_pages())
    registry = GeminiModelRegistry(settings=cfg, discovery_client=discovery)
    app.state.gemini_registry = registry

    planner_client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [FakeApiError(503, "busy"), FakeApiError(503, "busy")],
            "gemini-3.6-flash": [valid_draft("Fallback API plan")],
        }
    )
    app.dependency_overrides[get_planner_agent] = lambda: InstructionPlannerAgent(
        settings=cfg,
        client=planner_client,
        registry=registry,
    )

    with TestClient(app) as client:
        # Unauthenticated blocked
        assert client.get("/api/ai/status").status_code == 401
        assert client.post("/api/ai/refresh-models").status_code == 401
        assert client.get("/api/ai/models").status_code == 401

        assert client.post("/api/auth/login", json={"password": "test-password"}).status_code == 200

        status_resp = client.get("/api/ai/status")
        assert status_resp.status_code == 200
        assert "AIza-fake-test-key" not in status_resp.text
        assert "test-password" not in status_resp.text
        st = status_resp.json()
        assert st["primary_model"] == "gemini-3.8-flash"
        assert [m["model_id"] for m in st["eligible_models"]] == [
            "gemini-3.8-flash",
            "gemini-3.6-flash",
            "gemini-3.1-flash-lite",
        ]

        models_resp = client.get("/api/ai/models")
        assert models_resp.status_code == 200
        assert len(models_resp.json()) == 3
        assert "AIza-fake-test-key" not in models_resp.text

        # Run plan generation triggering fallback
        plan_resp = client.post(
            "/api/plans/generate",
            json={
                "prompt": "Replace Old Institute of Tech",
                "analysis": sample_analysis().model_dump(),
            },
        )
        assert plan_resp.status_code == 200
        plan_data = plan_resp.json()
        assert plan_data["model_used"] == "gemini-3.6-flash"
        assert plan_data["execution_info"]["fallback_occurred"] is True

        # Status now reflects last execution
        after_status = client.get("/api/ai/status").json()
        assert after_status["last_execution"]["actual_model_used"] == "gemini-3.6-flash"
        assert after_status["last_execution"]["fallback_occurred"] is True

        # Refresh endpoint forces discovery
        refresh_resp = client.post("/api/ai/refresh-models")
        assert refresh_resp.status_code == 200
        assert discovery.calls == 2


def test_discovery_failure_gracefully_attempts_primary_model():
    cfg = make_settings()
    failing_discovery = PaginatedMockDiscoveryClient(default_mock_pages(), fail_next=True)
    registry = GeminiModelRegistry(settings=cfg, discovery_client=failing_discovery)
    planner_client = ScriptedPlannerClient({"gemini-3.8-flash": [valid_draft("Primary OK")]})
    agent = InstructionPlannerAgent(settings=cfg, client=planner_client, registry=registry)

    plan = agent.create_plan("Replace college", sample_analysis())
    assert plan.model_used == "gemini-3.8-flash"
    st = registry.get_status(trigger_discovery=False)
    assert st.discovery_status == "discovery_failed"
    failing_discovery.fail_next = True
    registry.mark_model_rate_limited("gemini-3.8-flash")
    assert registry.get_candidate_model_ids() == []
    parsed_plan = json.loads(plan.model_dump_json())
    assert parsed_plan["execution_info"]["actual_model_used"] == "gemini-3.8-flash"


def test_gemini_response_schema_is_simplified_and_keeps_local_validation():
    from app.agents.planner import build_gemini_response_schema

    schema = build_gemini_response_schema()
    assert schema["type"] == "object"
    assert "properties" in schema
    assert "operations" in schema["properties"]

    unsupported = {
        "default", "maxLength", "minLength", "maxItems", "minItems",
        "minimum", "maximum", "exclusiveMinimum", "exclusiveMaximum", "pattern",
    }

    def walk(value):
        if isinstance(value, dict):
            assert not (set(value) & unsupported)
            for child in value.values():
                walk(child)
        elif isinstance(value, list):
            for child in value:
                walk(child)

    walk(schema)

    # Full limits and operation allowlists remain enforced by Pydantic after generation.
    assert GeminiPlanDraft.model_fields["operations"].metadata
    with pytest.raises(ValidationError):
        GeminiPlanDraft.model_validate(
            {
                "summary": "Invalid operation",
                "operations": [
                    {
                        "operation_id": "bad",
                        "operation_type": "execute_shell",
                        "description": "Must remain disallowed",
                    }
                ],
            }
        )

def test_oversized_gemini_plan_is_bounded_with_visible_warning():
    payload = {
        "summary": "Many edits",
        "operations": [
            {
                "operation_id": f"op-{index}",
                "operation_type": "replace_text",
                "description": f"Replace item {index}",
                "target_scope": "all",
                "old_text": f"old-{index}",
                "new_text": f"new-{index}",
            }
            for index in range(30)
        ],
    }

    draft = _validate_gemini_plan_payload(payload)

    assert len(draft.operations) == 25
    assert any("proposed 30 operations" in warning for warning in draft.warnings)
    assert draft.operations[0].operation_id == "op-0"
    assert draft.operations[-1].operation_id == "op-24"


def test_provider_error_logs_never_include_echoed_document_content(caplog):
    cfg = make_settings()
    registry = GeminiModelRegistry(
        settings=cfg,
        discovery_client=PaginatedMockDiscoveryClient(default_mock_pages()),
    )
    secret_document_text = "PRIVATE_DOCUMENT_SENTINEL_9F31"
    client = ScriptedPlannerClient(
        {
            "gemini-3.8-flash": [
                FakeApiError(503, f"Upstream unavailable: {secret_document_text}", "UNAVAILABLE"),
                FakeApiError(503, f"Upstream unavailable: {secret_document_text}", "UNAVAILABLE"),
            ],
            "gemini-3.6-flash": [
                FakeApiError(503, f"Upstream unavailable: {secret_document_text}", "UNAVAILABLE"),
                FakeApiError(503, f"Upstream unavailable: {secret_document_text}", "UNAVAILABLE"),
            ],
            "gemini-3.1-flash-lite": [
                FakeApiError(503, f"Upstream unavailable: {secret_document_text}", "UNAVAILABLE"),
                FakeApiError(503, f"Upstream unavailable: {secret_document_text}", "UNAVAILABLE"),
            ],
        }
    )
    agent = InstructionPlannerAgent(settings=cfg, client=client, registry=registry)

    with caplog.at_level("WARNING", logger="app.agents.planner"):
        with pytest.raises(HTTPException):
            agent.create_plan("Replace college", sample_analysis())

    assert secret_document_text not in caplog.text
    assert "provider_error_type=FakeApiError" in caplog.text

