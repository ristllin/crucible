"""Adversarial loop run management endpoints."""

from __future__ import annotations

import uuid
from datetime import datetime

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from crucible_core.schemas.config import RunConfig
from crucible_core.schemas.events import IterationSummary

router = APIRouter(prefix="/runs", tags=["runs"])


class RunState(BaseModel):
    """Current state of a run — stored in memory for now."""

    id: str
    config: RunConfig
    status: str = "created"
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    current_iteration: int = 0
    iterations: list[IterationSummary] = []
    total_findings: int = 0
    error: str | None = None


class CreateRunRequest(BaseModel):
    config: RunConfig


class AgentMessage(BaseModel):
    message: str


# In-memory storage — will be replaced with persistent storage
_runs: dict[str, RunState] = {}


@router.post("", response_model=RunState)
async def create_run(request: CreateRunRequest) -> RunState:
    """Create a new adversarial loop run."""
    run_id = str(uuid.uuid4())[:8]
    run = RunState(
        id=run_id,
        config=request.config,
        created_at=datetime.now(),
    )
    _runs[run_id] = run
    # TODO: Start the orchestrator loop via worker task
    return run


@router.get("", response_model=list[RunState])
async def list_runs() -> list[RunState]:
    """List all runs."""
    return sorted(_runs.values(), key=lambda r: r.created_at, reverse=True)


@router.get("/{run_id}", response_model=RunState)
async def get_run(run_id: str) -> RunState:
    """Get run details including current state and iterations."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run


@router.delete("/{run_id}")
async def cancel_run(run_id: str) -> dict:
    """Cancel a running loop."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    if run.status not in ("running", "created"):
        raise HTTPException(status_code=400, detail=f"Run is {run.status}, cannot cancel")
    run.status = "cancelled"
    run.completed_at = datetime.now()
    return {"id": run_id, "status": "cancelled"}


@router.get("/{run_id}/iterations", response_model=list[IterationSummary])
async def get_iterations(run_id: str) -> list[IterationSummary]:
    """Get iteration history with drill-down data."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return run.iterations


@router.get("/{run_id}/iterations/{iteration}", response_model=IterationSummary)
async def get_iteration(run_id: str, iteration: int) -> IterationSummary:
    """Get a single iteration's details."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    if iteration < 0 or iteration >= len(run.iterations):
        raise HTTPException(status_code=404, detail=f"Iteration {iteration} not found")
    return run.iterations[iteration]


@router.post("/{run_id}/agents/{agent}/message")
async def send_agent_message(run_id: str, agent: str, msg: AgentMessage) -> dict:
    """Send a message to an agent (red_team or ciso) during a run."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    if agent not in ("red_team", "ciso"):
        raise HTTPException(status_code=400, detail=f"Unknown agent: {agent}. Use 'red_team' or 'ciso'")
    if run.status != "running":
        raise HTTPException(status_code=400, detail=f"Run is {run.status}, cannot send messages")
    # TODO: Route message to the orchestrator's interaction handler
    return {"run_id": run_id, "agent": agent, "status": "message_queued", "message": msg.message}


# SSE endpoint placeholder — will be implemented with sse-starlette
@router.get("/{run_id}/events")
async def get_events(run_id: str) -> dict:
    """SSE stream of real-time events (placeholder — will use sse-starlette)."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
    return {"run_id": run_id, "status": run.status, "message": "SSE streaming will be implemented with sse-starlette"}
