"""Orchestrator state machine.

Manages the lifecycle of an adversarial loop run with well-defined
state transitions and guards.
"""

from __future__ import annotations

from enum import StrEnum


class LoopPhase(StrEnum):
    IDLE = "IDLE"
    RED_TEAM_RUNNING = "RED_TEAM_RUNNING"
    CISO_ANALYZING = "CISO_ANALYZING"
    CISO_PATCHING = "CISO_PATCHING"
    VERIFYING = "VERIFYING"
    WAITING_FOR_HUMAN = "WAITING_FOR_HUMAN"
    CONVERGED = "CONVERGED"
    REPORTING = "REPORTING"
    COMPLETE = "COMPLETE"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"


# Valid state transitions
_TRANSITIONS: dict[LoopPhase, set[LoopPhase]] = {
    LoopPhase.IDLE: {LoopPhase.RED_TEAM_RUNNING, LoopPhase.FAILED, LoopPhase.CANCELLED},
    LoopPhase.RED_TEAM_RUNNING: {
        LoopPhase.CISO_ANALYZING,
        LoopPhase.WAITING_FOR_HUMAN,
        LoopPhase.FAILED,
        LoopPhase.CANCELLED,
    },
    LoopPhase.CISO_ANALYZING: {
        LoopPhase.CISO_PATCHING,
        LoopPhase.VERIFYING,  # when there's nothing to patch (no findings or auto_patch=False)
        LoopPhase.WAITING_FOR_HUMAN,
        LoopPhase.FAILED,
        LoopPhase.CANCELLED,
    },
    LoopPhase.CISO_PATCHING: {
        LoopPhase.VERIFYING,
        LoopPhase.WAITING_FOR_HUMAN,
        LoopPhase.FAILED,
        LoopPhase.CANCELLED,
    },
    LoopPhase.VERIFYING: {
        LoopPhase.RED_TEAM_RUNNING,  # next iteration
        LoopPhase.CONVERGED,
        LoopPhase.WAITING_FOR_HUMAN,
        LoopPhase.FAILED,
        LoopPhase.CANCELLED,
    },
    LoopPhase.WAITING_FOR_HUMAN: {
        LoopPhase.RED_TEAM_RUNNING,
        LoopPhase.CISO_ANALYZING,
        LoopPhase.CISO_PATCHING,
        LoopPhase.VERIFYING,
        LoopPhase.CANCELLED,
        LoopPhase.FAILED,
    },
    LoopPhase.CONVERGED: {LoopPhase.REPORTING, LoopPhase.FAILED},
    LoopPhase.REPORTING: {LoopPhase.COMPLETE, LoopPhase.FAILED},
    LoopPhase.COMPLETE: set(),
    LoopPhase.FAILED: set(),
    LoopPhase.CANCELLED: set(),
}


class StateMachine:
    """Manages loop phase transitions with validation."""

    def __init__(self) -> None:
        self._phase = LoopPhase.IDLE

    @property
    def phase(self) -> LoopPhase:
        return self._phase

    @property
    def is_terminal(self) -> bool:
        return self._phase in (LoopPhase.COMPLETE, LoopPhase.FAILED, LoopPhase.CANCELLED)

    @property
    def is_running(self) -> bool:
        return self._phase not in (
            LoopPhase.IDLE,
            LoopPhase.COMPLETE,
            LoopPhase.FAILED,
            LoopPhase.CANCELLED,
        )

    def can_transition(self, to: LoopPhase) -> bool:
        return to in _TRANSITIONS.get(self._phase, set())

    def transition(self, to: LoopPhase) -> LoopPhase:
        """Transition to a new phase. Raises ValueError if the transition is invalid."""
        if not self.can_transition(to):
            raise ValueError(
                f"Invalid transition: {self._phase} -> {to}. "
                f"Valid targets: {_TRANSITIONS.get(self._phase, set())}"
            )
        previous = self._phase
        self._phase = to
        return previous
