"""Convergence detection for the adversarial loop.

Determines when to stop iterating based on:
- No new findings for N consecutive iterations
- Max iterations reached
- Max wall-clock time exceeded
"""

from __future__ import annotations

import time

from crucible_core.schemas.config import RunConfig
from crucible_core.schemas.events import FindingDelta


class ConvergenceChecker:
    """Tracks convergence conditions across iterations."""

    def __init__(self, config: RunConfig) -> None:
        self._max_iterations = config.max_iterations
        self._max_time = config.max_time_seconds
        self._threshold = config.convergence_threshold
        self._start_time = time.monotonic()
        self._consecutive_empty = 0
        self._iteration = 0

    @property
    def iteration(self) -> int:
        return self._iteration

    @property
    def elapsed_seconds(self) -> float:
        return time.monotonic() - self._start_time

    def record_iteration(self, delta: FindingDelta) -> None:
        """Record the results of an iteration for convergence tracking."""
        self._iteration += 1
        if len(delta.new_findings) == 0 and len(delta.regressed_findings) == 0:
            self._consecutive_empty += 1
        else:
            self._consecutive_empty = 0

    def should_stop(self) -> tuple[bool, str]:
        """Check if the loop should stop.

        Returns (should_stop, reason).
        """
        if self._iteration >= self._max_iterations:
            return True, f"Max iterations reached ({self._max_iterations})"

        if self.elapsed_seconds >= self._max_time:
            return True, f"Max time exceeded ({self._max_time}s)"

        if self._consecutive_empty >= self._threshold:
            return True, (
                f"Converged: {self._consecutive_empty} consecutive iterations "
                f"with no new findings (threshold: {self._threshold})"
            )

        return False, ""
