"""Edit planning endpoints backed by Gemini InstructionPlannerAgent."""

from __future__ import annotations

import anyio
from fastapi import APIRouter, Depends

from app.agents.planner import InstructionPlannerAgent
from app.core.config import Settings, get_settings
from app.core.security import SessionPayload, require_authenticated_session
from app.schemas.plan import EditPlan, PlanRequest

router = APIRouter(prefix="/plans", tags=["plans"])


def get_planner_agent(settings: Settings = Depends(get_settings)) -> InstructionPlannerAgent:
    return InstructionPlannerAgent(settings=settings)


@router.post("/generate", response_model=EditPlan)
async def generate_edit_plan(
    payload: PlanRequest,
    _session: SessionPayload = Depends(require_authenticated_session),
    planner: InstructionPlannerAgent = Depends(get_planner_agent),
) -> EditPlan:
    """Generate a structured edit plan for user review without mutating any document."""
    return await anyio.to_thread.run_sync(
        planner.create_plan,
        payload.prompt,
        payload.analysis,
    )
