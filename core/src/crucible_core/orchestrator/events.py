"""Event emitter for the adversarial loop.

Emits LoopEvent objects that are consumed by the backend SSE endpoint
and forwarded to the frontend for real-time UI updates.
"""

from __future__ import annotations

import asyncio
import logging
from collections import defaultdict
from datetime import datetime, timezone
from typing import Any, AsyncIterator

from crucible_core.schemas.events import EventType, LoopEvent

logger = logging.getLogger(__name__)


class EventEmitter:
    """Emits and broadcasts events for a specific run."""

    def __init__(self, run_id: str) -> None:
        self._run_id = run_id
        self._subscribers: list[asyncio.Queue[LoopEvent]] = []
        self._history: list[LoopEvent] = []

    @property
    def history(self) -> list[LoopEvent]:
        return list(self._history)

    def subscribe(self) -> asyncio.Queue[LoopEvent]:
        """Create a new subscriber queue that receives all future events."""
        queue: asyncio.Queue[LoopEvent] = asyncio.Queue()
        self._subscribers.append(queue)
        return queue

    def unsubscribe(self, queue: asyncio.Queue[LoopEvent]) -> None:
        """Remove a subscriber queue."""
        self._subscribers = [q for q in self._subscribers if q is not queue]

    async def emit(
        self,
        event_type: EventType,
        *,
        iteration: int | None = None,
        agent: str | None = None,
        data: dict[str, Any] | None = None,
        message: str = "",
    ) -> LoopEvent:
        """Emit an event to all subscribers."""
        event = LoopEvent(
            event_type=event_type,
            run_id=self._run_id,
            timestamp=datetime.now(timezone.utc),
            iteration=iteration,
            agent=agent,
            data=data or {},
            message=message,
        )

        self._history.append(event)

        for queue in self._subscribers:
            try:
                queue.put_nowait(event)
            except asyncio.QueueFull:
                logger.warning("Event queue full for run %s, dropping event", self._run_id)

        return event

    async def stream(self) -> AsyncIterator[LoopEvent]:
        """Async iterator that yields events as they are emitted.

        Yields all historical events first, then live events.
        """
        for event in self._history:
            yield event

        queue = self.subscribe()
        try:
            while True:
                event = await queue.get()
                yield event
        finally:
            self.unsubscribe(queue)


# Global registry of emitters by run_id
_emitters: dict[str, EventEmitter] = {}


def get_emitter(run_id: str) -> EventEmitter:
    """Get or create an event emitter for a run."""
    if run_id not in _emitters:
        _emitters[run_id] = EventEmitter(run_id)
    return _emitters[run_id]


def remove_emitter(run_id: str) -> None:
    """Remove an emitter when a run is complete."""
    _emitters.pop(run_id, None)
