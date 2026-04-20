"""Event schemas for real-time UI updates via SSE.

Every state transition and significant action in the adversarial loop emits
an event that the frontend consumes to update the UI in real-time.
"""

from __future__ import annotations

from datetime import datetime
from enum import StrEnum
from typing import Any

from pydantic import BaseModel, Field

from crucible_core.schemas.cve import Severity


class EventType(StrEnum):
    # Loop lifecycle
    RUN_STARTED = "run_started"
    RUN_COMPLETED = "run_completed"
    RUN_FAILED = "run_failed"
    RUN_CANCELLED = "run_cancelled"

    # Phase transitions
    ITERATION_STARTED = "iteration_started"
    ITERATION_COMPLETED = "iteration_completed"
    RED_TEAM_STARTED = "red_team_started"
    RED_TEAM_COMPLETED = "red_team_completed"
    CISO_STARTED = "ciso_started"
    CISO_COMPLETED = "ciso_completed"
    VERIFICATION_STARTED = "verification_started"
    VERIFICATION_COMPLETED = "verification_completed"
    CONVERGENCE_REACHED = "convergence_reached"

    # Findings
    FINDING_DISCOVERED = "finding_discovered"
    FINDING_PATCHED = "finding_patched"
    FINDING_VERIFIED = "finding_verified"
    FINDING_REGRESSED = "finding_regressed"

    # Agent interaction
    AGENT_MESSAGE_SENT = "agent_message_sent"
    AGENT_MESSAGE_RECEIVED = "agent_message_received"
    AGENT_TOOL_CALL = "agent_tool_call"
    AGENT_TOOL_RESULT = "agent_tool_result"
    AGENT_STREAM_CHUNK = "agent_stream_chunk"

    # Human-in-the-loop
    WAITING_FOR_HUMAN = "waiting_for_human"
    HUMAN_INPUT_RECEIVED = "human_input_received"
    HUMAN_TIMEOUT = "human_timeout"

    # Progress
    SCAN_PROGRESS = "scan_progress"
    PATCH_PROPOSED = "patch_proposed"
    PATCH_APPLIED = "patch_applied"


class LoopEvent(BaseModel):
    """A single event emitted during an adversarial loop run."""

    event_type: EventType
    run_id: str
    timestamp: datetime = Field(default_factory=lambda: datetime.now())
    iteration: int | None = None
    agent: str | None = Field(default=None, description="red_team or ciso")
    data: dict[str, Any] = Field(default_factory=dict, description="Event-specific payload")
    message: str = Field(default="", description="Human-readable description")


class FindingDelta(BaseModel):
    """Changes in findings between two iterations."""

    new_findings: list[str] = Field(default_factory=list, description="Finding IDs discovered in this iteration")
    resolved_findings: list[str] = Field(default_factory=list, description="Finding IDs patched in this iteration")
    regressed_findings: list[str] = Field(default_factory=list, description="Finding IDs that reappeared")
    unchanged_findings: list[str] = Field(default_factory=list, description="Finding IDs still open")


class IterationSummary(BaseModel):
    """Summary of a single adversarial loop iteration."""

    iteration: int
    started_at: datetime
    completed_at: datetime | None = None
    duration_seconds: float | None = None

    # Red team results
    red_team_findings_count: int = 0
    red_team_exploited_count: int = 0
    red_team_actions: list[str] = Field(default_factory=list, description="Skills/tools the agent used")

    # CISO results
    ciso_patches_proposed: int = 0
    ciso_patches_applied: int = 0

    # Deltas
    delta: FindingDelta = Field(default_factory=FindingDelta)

    # CVE compliance
    cves_detected: list[str] = Field(default_factory=list, description="CVE IDs successfully detected")
    cves_missed: list[str] = Field(default_factory=list, description="CVE IDs not yet found")

    # Severity breakdown
    severity_counts: dict[Severity, int] = Field(default_factory=dict)
