"""Main adversarial loop engine.

Orchestrates the red team -> CISO -> verify cycle with state machine
management, convergence detection, event emission, and human interaction.
"""

from __future__ import annotations

import logging
from datetime import datetime, timezone
from pathlib import Path

from crucible_core.agents.base import AgentAdapter
from crucible_core.agents.ciso_adapter import CISOAdapter
from crucible_core.agents.redteam_adapter import RedTeamAdapter
from crucible_core.orchestrator.convergence import ConvergenceChecker
from crucible_core.orchestrator.events import EventEmitter
from crucible_core.orchestrator.interaction import InteractionHandler
from crucible_core.orchestrator.state import LoopPhase, StateMachine
from crucible_core.schemas.config import InteractionMode, RunConfig
from crucible_core.schemas.events import EventType, FindingDelta, IterationSummary
from crucible_core.schemas.finding import Finding, FindingStatus

logger = logging.getLogger(__name__)


class AdversarialLoop:
    """Runs the adversarial hardening loop."""

    def __init__(
        self,
        run_id: str,
        config: RunConfig,
        workspace: Path,
        emitter: EventEmitter,
        red_team: AgentAdapter | None = None,
        ciso: AgentAdapter | None = None,
    ) -> None:
        self._run_id = run_id
        self._config = config
        self._workspace = workspace
        self._emitter = emitter
        self._state = StateMachine()
        self._convergence = ConvergenceChecker(config)
        self._interaction = InteractionHandler(config.human_timeout_seconds)

        self._red_team = red_team or RedTeamAdapter()
        self._ciso = ciso or CISOAdapter()

        self._all_findings: dict[str, Finding] = {}
        self._iteration_summaries: list[IterationSummary] = []
        self._cancelled = False

    @property
    def state(self) -> StateMachine:
        return self._state

    @property
    def findings(self) -> list[Finding]:
        return list(self._all_findings.values())

    @property
    def iterations(self) -> list[IterationSummary]:
        return list(self._iteration_summaries)

    @property
    def interaction(self) -> InteractionHandler:
        return self._interaction

    def cancel(self) -> None:
        self._cancelled = True

    async def run(self) -> None:
        """Execute the full adversarial loop."""
        try:
            # Initialize agents
            await self._red_team.initialize(self._workspace, self._config.red_team)
            await self._ciso.initialize(self._workspace, self._config.ciso)

            await self._emitter.emit(
                EventType.RUN_STARTED,
                message=f"Starting adversarial loop (max {self._config.max_iterations} iterations)",
                data={"config": self._config.model_dump(mode="json")},
            )

            # Main loop
            while not self._cancelled:
                should_stop, reason = self._convergence.should_stop()
                if should_stop:
                    self._state.transition(LoopPhase.CONVERGED)
                    await self._emitter.emit(
                        EventType.CONVERGENCE_REACHED,
                        message=reason,
                        iteration=self._convergence.iteration,
                    )
                    break

                await self._run_iteration()

            if self._cancelled:
                self._state.transition(LoopPhase.CANCELLED)
                await self._emitter.emit(EventType.RUN_CANCELLED, message="Run cancelled by user")
            else:
                # Reporting phase
                self._state.transition(LoopPhase.REPORTING)
                self._state.transition(LoopPhase.COMPLETE)
                await self._emitter.emit(
                    EventType.RUN_COMPLETED,
                    message=f"Completed after {self._convergence.iteration} iterations",
                    data={
                        "total_findings": len(self._all_findings),
                        "open_findings": sum(
                            1 for f in self._all_findings.values() if f.status == FindingStatus.OPEN
                        ),
                        "elapsed_seconds": self._convergence.elapsed_seconds,
                    },
                )

        except Exception as e:
            logger.exception("Adversarial loop failed")
            if self._state.can_transition(LoopPhase.FAILED):
                self._state.transition(LoopPhase.FAILED)
            await self._emitter.emit(
                EventType.RUN_FAILED,
                message=f"Run failed: {e}",
                data={"error": str(e)},
            )
            raise
        finally:
            await self._red_team.cleanup()
            await self._ciso.cleanup()

    async def _run_iteration(self) -> None:
        """Execute a single red team -> CISO -> verify iteration."""
        iteration_num = self._convergence.iteration + 1
        iter_start = datetime.now(timezone.utc)

        summary = IterationSummary(
            iteration=iteration_num,
            started_at=iter_start,
        )

        await self._emitter.emit(
            EventType.ITERATION_STARTED,
            iteration=iteration_num,
            message=f"Starting iteration {iteration_num}",
        )

        # --- Red Team Phase ---
        self._state.transition(LoopPhase.RED_TEAM_RUNNING)
        await self._emitter.emit(
            EventType.RED_TEAM_STARTED,
            iteration=iteration_num,
            agent="red_team",
        )

        # Check for human messages to the red team
        human_context = self._get_human_context("red_team")

        new_findings = await self._red_team.scan(context=human_context)
        summary.red_team_findings_count = len(new_findings)
        summary.red_team_exploited_count = sum(1 for f in new_findings if f.exploited)

        # Emit individual finding events
        for finding in new_findings:
            finding.discovered_in_iteration = iteration_num
            await self._emitter.emit(
                EventType.FINDING_DISCOVERED,
                iteration=iteration_num,
                agent="red_team",
                data={"finding_id": finding.id, "severity": finding.severity, "title": finding.title},
                message=f"Found: [{finding.severity}] {finding.title}",
            )

        await self._emitter.emit(
            EventType.RED_TEAM_COMPLETED,
            iteration=iteration_num,
            agent="red_team",
            data={"findings_count": len(new_findings)},
        )

        # --- Handle interactive mode pause ---
        if self._config.interaction_mode != InteractionMode.AUTO:
            await self._handle_interaction_pause(iteration_num)

        if self._cancelled:
            return

        # --- CISO Analysis Phase ---
        self._state.transition(LoopPhase.CISO_ANALYZING)
        await self._emitter.emit(
            EventType.CISO_STARTED,
            iteration=iteration_num,
            agent="ciso",
            message="CISO analyzing findings",
        )

        # Compute finding delta
        delta = self._compute_delta(new_findings, iteration_num)
        summary.delta = delta

        # Update all_findings
        for finding in new_findings:
            if finding.id not in self._all_findings:
                self._all_findings[finding.id] = finding

        # --- CISO Patching Phase ---
        open_findings = [f for f in self._all_findings.values() if f.status == FindingStatus.OPEN]

        if open_findings and self._config.auto_patch:
            self._state.transition(LoopPhase.CISO_PATCHING)

            human_context = self._get_human_context("ciso")
            patches = await self._ciso.patch(open_findings, context=human_context)

            summary.ciso_patches_proposed = len(patches)

            for filepath, content in patches.items():
                await self._emitter.emit(
                    EventType.PATCH_PROPOSED,
                    iteration=iteration_num,
                    agent="ciso",
                    data={"file": filepath},
                    message=f"Patch proposed for {filepath}",
                )

                # Apply patch to workspace
                target = self._workspace / filepath
                if target.exists():
                    target.write_text(content, encoding="utf-8")
                    summary.ciso_patches_applied += 1

                    await self._emitter.emit(
                        EventType.PATCH_APPLIED,
                        iteration=iteration_num,
                        agent="ciso",
                        data={"file": filepath},
                    )

            # Mark patched findings
            for finding in open_findings:
                if finding.source_file and finding.source_file in patches:
                    finding.status = FindingStatus.PATCHED
                    finding.patched_in_iteration = iteration_num
                    delta.resolved_findings.append(finding.id)

                    await self._emitter.emit(
                        EventType.FINDING_PATCHED,
                        iteration=iteration_num,
                        agent="ciso",
                        data={"finding_id": finding.id},
                    )

        await self._emitter.emit(
            EventType.CISO_COMPLETED,
            iteration=iteration_num,
            agent="ciso",
            data={
                "patches_proposed": summary.ciso_patches_proposed,
                "patches_applied": summary.ciso_patches_applied,
            },
        )

        # --- Verification Phase ---
        self._state.transition(LoopPhase.VERIFYING)
        await self._emitter.emit(
            EventType.VERIFICATION_STARTED,
            iteration=iteration_num,
        )

        # Record iteration for convergence tracking
        self._convergence.record_iteration(delta)

        summary.completed_at = datetime.now(timezone.utc)
        summary.duration_seconds = (summary.completed_at - iter_start).total_seconds()
        self._iteration_summaries.append(summary)

        await self._emitter.emit(
            EventType.ITERATION_COMPLETED,
            iteration=iteration_num,
            data={
                "new_findings": len(delta.new_findings),
                "resolved": len(delta.resolved_findings),
                "duration_seconds": summary.duration_seconds,
            },
            message=(
                f"Iteration {iteration_num} complete: "
                f"{len(delta.new_findings)} new, {len(delta.resolved_findings)} resolved"
            ),
        )

        await self._emitter.emit(
            EventType.VERIFICATION_COMPLETED,
            iteration=iteration_num,
        )

    def _compute_delta(self, new_findings: list[Finding], iteration: int) -> FindingDelta:
        """Compute the delta between previous findings and new scan results."""
        new_ids = {f.id for f in new_findings}
        existing_ids = set(self._all_findings.keys())

        delta = FindingDelta(
            new_findings=[fid for fid in new_ids if fid not in existing_ids],
            regressed_findings=[
                fid
                for fid in new_ids
                if fid in existing_ids and self._all_findings[fid].status == FindingStatus.PATCHED
            ],
            unchanged_findings=[fid for fid in new_ids if fid in existing_ids],
        )

        return delta

    def _get_human_context(self, agent: str) -> str | None:
        """Get any pending human messages for an agent as context."""
        messages = self._interaction.get_pending_messages_for(agent)
        if not messages:
            return None
        return "\n".join(f"[Human]: {m.content}" for m in messages)

    async def _handle_interaction_pause(self, iteration: int) -> None:
        """Pause for human input in interactive/supervised modes."""
        self._state.transition(LoopPhase.WAITING_FOR_HUMAN)
        await self._emitter.emit(
            EventType.WAITING_FOR_HUMAN,
            iteration=iteration,
            message="Waiting for human input (or timeout to auto-continue)",
        )

        msg = await self._interaction.wait_for_human_input()
        if msg:
            await self._emitter.emit(
                EventType.HUMAN_INPUT_RECEIVED,
                iteration=iteration,
                data={"content": msg.content, "recipient": msg.recipient},
                message=f"Human message for {msg.recipient}: {msg.content[:100]}",
            )
        else:
            await self._emitter.emit(
                EventType.HUMAN_TIMEOUT,
                iteration=iteration,
                message="No human input received, auto-continuing",
            )

        # Transition back — the next phase will transition from WAITING_FOR_HUMAN
        # The state machine allows WAITING_FOR_HUMAN -> any active phase
