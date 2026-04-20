"""Abstract agent adapter interface.

All agents (red team, CISO, static analyzer) implement this interface
so the orchestrator can drive them uniformly.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import AsyncIterator

from crucible_core.schemas.finding import Finding
from crucible_core.schemas.provider import ProviderConfig


class AgentAdapter(ABC):
    """Base class for all agent adapters."""

    @abstractmethod
    async def initialize(self, workspace: Path, config: ProviderConfig) -> None:
        """Initialize the agent with a workspace and model configuration."""

    @abstractmethod
    async def scan(self, context: str | None = None) -> list[Finding]:
        """Run the agent's scanning/analysis and return findings.

        Args:
            context: Optional additional context from human messages.
        """

    @abstractmethod
    async def patch(self, findings: list[Finding], context: str | None = None) -> dict[str, str]:
        """Propose patches for the given findings.

        Args:
            findings: Findings to patch.
            context: Optional additional context from human messages.

        Returns:
            Dict of {filepath: patched_content}.
        """

    @abstractmethod
    async def stream_output(self) -> AsyncIterator[str]:
        """Stream agent output (tool calls, reasoning, etc.) for the UI."""

    @abstractmethod
    async def cleanup(self) -> None:
        """Clean up agent resources (kill containers, close sessions, etc.)."""
