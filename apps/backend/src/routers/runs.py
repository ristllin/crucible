"""Adversarial loop run management endpoints."""

from __future__ import annotations

import asyncio
import json
import logging
import tempfile
import uuid
from datetime import datetime, timezone
from pathlib import Path

from fastapi import APIRouter, BackgroundTasks, HTTPException
from pydantic import BaseModel
from sse_starlette.sse import EventSourceResponse

from crucible_core.orchestrator.events import EventEmitter, get_emitter, remove_emitter
from crucible_core.orchestrator.loop import AdversarialLoop
from crucible_core.schemas.config import RunConfig
from crucible_core.schemas.events import IterationSummary, LoopEvent
from crucible_core.schemas.finding import Finding

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/runs", tags=["runs"])


class RunState(BaseModel):
    """Current state of a run."""

    id: str
    config: RunConfig
    status: str = "created"
    created_at: datetime
    started_at: datetime | None = None
    completed_at: datetime | None = None
    current_iteration: int = 0
    iterations: list[IterationSummary] = []
    findings: list[Finding] = []
    total_findings: int = 0
    error: str | None = None


class CreateRunRequest(BaseModel):
    config: RunConfig


class AgentMessageRequest(BaseModel):
    message: str


# In-memory storage
_runs: dict[str, RunState] = {}
_loops: dict[str, AdversarialLoop] = {}


async def _run_loop(run_id: str, config: RunConfig) -> None:
    """Background task that runs the adversarial loop."""
    run = _runs.get(run_id)
    if not run:
        return

    workspace = Path(tempfile.mkdtemp(prefix=f"crucible-run-{run_id}-"))

    # If source path is configured, copy files into workspace
    if config.source_path:
        src = Path(config.source_path)
        if src.exists():
            import shutil
            shutil.copytree(src, workspace, dirs_exist_ok=True)

    emitter = get_emitter(run_id)
    loop = AdversarialLoop(
        run_id=run_id,
        config=config,
        workspace=workspace,
        emitter=emitter,
    )
    _loops[run_id] = loop

    run.status = "running"
    run.started_at = datetime.now(timezone.utc)

    try:
        await loop.run()
        run.status = loop.state.phase.value
        run.findings = loop.findings
        run.total_findings = len(loop.findings)
        run.iterations = loop.iterations
        run.current_iteration = len(loop.iterations)
    except Exception as e:
        logger.exception("Run %s failed", run_id)
        run.status = "FAILED"
        run.error = str(e)
    finally:
        run.completed_at = datetime.now(timezone.utc)
        _loops.pop(run_id, None)


@router.post("", response_model=RunState)
async def create_run(request: CreateRunRequest, bg: BackgroundTasks) -> RunState:
    """Create and start a new adversarial loop run."""
    run_id = str(uuid.uuid4())[:8]
    run = RunState(
        id=run_id,
        config=request.config,
        created_at=datetime.now(timezone.utc),
    )
    _runs[run_id] = run
    bg.add_task(_run_loop, run_id, request.config)
    return run


@router.get("", response_model=list[RunState])
async def list_runs() -> list[RunState]:
    """List all runs."""
    return sorted(_runs.values(), key=lambda r: r.created_at, reverse=True)


@router.get("/{run_id}", response_model=RunState)
async def get_run(run_id: str) -> RunState:
    """Get run details including current state, findings, and iterations."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    # Sync live data from the loop if it's still running
    loop = _loops.get(run_id)
    if loop:
        run.findings = loop.findings
        run.total_findings = len(loop.findings)
        run.iterations = loop.iterations
        run.current_iteration = len(loop.iterations)
        run.status = loop.state.phase.value

    return run


@router.delete("/{run_id}")
async def cancel_run(run_id: str) -> dict[str, str]:
    """Cancel a running loop."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    loop = _loops.get(run_id)
    if loop:
        loop.cancel()
        return {"id": run_id, "status": "cancelling"}

    if run.status not in ("running", "created"):
        raise HTTPException(status_code=400, detail=f"Run is {run.status}, cannot cancel")

    run.status = "cancelled"
    run.completed_at = datetime.now(timezone.utc)
    return {"id": run_id, "status": "cancelled"}


@router.get("/{run_id}/iterations", response_model=list[IterationSummary])
async def get_iterations(run_id: str) -> list[IterationSummary]:
    """Get iteration history."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    loop = _loops.get(run_id)
    if loop:
        return loop.iterations
    return run.iterations


@router.get("/{run_id}/iterations/{iteration}", response_model=IterationSummary)
async def get_iteration(run_id: str, iteration: int) -> IterationSummary:
    """Get a single iteration's details."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    iters = run.iterations
    loop = _loops.get(run_id)
    if loop:
        iters = loop.iterations

    if iteration < 1 or iteration > len(iters):
        raise HTTPException(status_code=404, detail=f"Iteration {iteration} not found")
    return iters[iteration - 1]


@router.post("/{run_id}/agents/{agent}/message")
async def send_agent_message(run_id: str, agent: str, msg: AgentMessageRequest) -> dict[str, str]:
    """Send a message to an agent (red_team or ciso) during a run."""
    if agent not in ("red_team", "ciso"):
        raise HTTPException(status_code=400, detail=f"Unknown agent: {agent}. Use 'red_team' or 'ciso'")

    loop = _loops.get(run_id)
    if not loop:
        run = _runs.get(run_id)
        if not run:
            raise HTTPException(status_code=404, detail=f"Run {run_id} not found")
        raise HTTPException(status_code=400, detail=f"Run is not active")

    loop.interaction.send_to_agent(agent, msg.message)
    return {"run_id": run_id, "agent": agent, "status": "message_queued"}


@router.get("/{run_id}/events")
async def get_events(run_id: str) -> EventSourceResponse:
    """SSE stream of real-time events for a run."""
    run = _runs.get(run_id)
    if not run:
        raise HTTPException(status_code=404, detail=f"Run {run_id} not found")

    emitter = get_emitter(run_id)

    async def event_generator():
        async for event in emitter.stream():
            yield {
                "event": event.event_type.value,
                "data": event.model_dump_json(),
            }
            # Stop streaming when run is terminal
            if event.event_type.value in ("run_completed", "run_failed", "run_cancelled"):
                break

    return EventSourceResponse(event_generator())
