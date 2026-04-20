"""Human-in-the-loop interaction handler.

Manages message passing between users and agents during a run.
In interactive/supervised modes, the orchestrator pauses between
phases and waits for optional human input.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime, timezone

logger = logging.getLogger(__name__)


@dataclass
class AgentMessage:
    """A message exchanged between a human and an agent."""

    sender: str  # "human" or "red_team" or "ciso"
    recipient: str  # "red_team" or "ciso" or "human"
    content: str
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


class InteractionHandler:
    """Manages human-agent interaction during a run."""

    def __init__(self, timeout_seconds: int = 300) -> None:
        self._timeout = timeout_seconds
        self._messages: list[AgentMessage] = []
        self._pending_input: asyncio.Event = asyncio.Event()
        self._input_queue: asyncio.Queue[AgentMessage] = asyncio.Queue()

    @property
    def messages(self) -> list[AgentMessage]:
        return list(self._messages)

    def send_to_agent(self, agent: str, content: str) -> AgentMessage:
        """Queue a human message for an agent."""
        msg = AgentMessage(sender="human", recipient=agent, content=content)
        self._messages.append(msg)
        self._input_queue.put_nowait(msg)
        self._pending_input.set()
        return msg

    def record_agent_response(self, agent: str, content: str) -> AgentMessage:
        """Record an agent's response to a human message."""
        msg = AgentMessage(sender=agent, recipient="human", content=content)
        self._messages.append(msg)
        return msg

    async def wait_for_human_input(self, timeout: int | None = None) -> AgentMessage | None:
        """Wait for human input with timeout.

        Returns the message if received, None if timed out.
        """
        wait_time = timeout or self._timeout
        try:
            return await asyncio.wait_for(self._input_queue.get(), timeout=wait_time)
        except asyncio.TimeoutError:
            return None

    def get_pending_messages_for(self, agent: str) -> list[AgentMessage]:
        """Get all unprocessed human messages for a specific agent."""
        pending: list[AgentMessage] = []
        remaining: list[AgentMessage] = []

        # Drain the queue completely first
        while not self._input_queue.empty():
            try:
                msg = self._input_queue.get_nowait()
                if msg.recipient == agent:
                    pending.append(msg)
                else:
                    remaining.append(msg)
            except asyncio.QueueEmpty:
                break

        # Put back messages for other agents
        for msg in remaining:
            self._input_queue.put_nowait(msg)

        return pending
