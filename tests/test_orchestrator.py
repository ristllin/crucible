"""Tests for orchestrator components: state machine, convergence, events, interaction."""

import asyncio

import pytest

from crucible_core.orchestrator.convergence import ConvergenceChecker
from crucible_core.orchestrator.events import EventEmitter
from crucible_core.orchestrator.interaction import InteractionHandler
from crucible_core.orchestrator.state import LoopPhase, StateMachine
from crucible_core.schemas.config import RunConfig
from crucible_core.schemas.events import EventType, FindingDelta


class TestStateMachine:
    def test_initial_state(self) -> None:
        sm = StateMachine()
        assert sm.phase == LoopPhase.IDLE
        assert not sm.is_running
        assert not sm.is_terminal

    def test_valid_transition(self) -> None:
        sm = StateMachine()
        prev = sm.transition(LoopPhase.RED_TEAM_RUNNING)
        assert prev == LoopPhase.IDLE
        assert sm.phase == LoopPhase.RED_TEAM_RUNNING
        assert sm.is_running

    def test_invalid_transition(self) -> None:
        sm = StateMachine()
        with pytest.raises(ValueError, match="Invalid transition"):
            sm.transition(LoopPhase.COMPLETE)

    def test_terminal_states(self) -> None:
        sm = StateMachine()
        sm.transition(LoopPhase.FAILED)
        assert sm.is_terminal
        assert not sm.is_running

    def test_full_happy_path(self) -> None:
        sm = StateMachine()
        sm.transition(LoopPhase.RED_TEAM_RUNNING)
        sm.transition(LoopPhase.CISO_ANALYZING)
        sm.transition(LoopPhase.CISO_PATCHING)
        sm.transition(LoopPhase.VERIFYING)
        sm.transition(LoopPhase.CONVERGED)
        sm.transition(LoopPhase.REPORTING)
        sm.transition(LoopPhase.COMPLETE)
        assert sm.is_terminal

    def test_loop_back(self) -> None:
        sm = StateMachine()
        sm.transition(LoopPhase.RED_TEAM_RUNNING)
        sm.transition(LoopPhase.CISO_ANALYZING)
        sm.transition(LoopPhase.CISO_PATCHING)
        sm.transition(LoopPhase.VERIFYING)
        sm.transition(LoopPhase.RED_TEAM_RUNNING)  # next iteration
        assert sm.phase == LoopPhase.RED_TEAM_RUNNING

    def test_can_transition(self) -> None:
        sm = StateMachine()
        assert sm.can_transition(LoopPhase.RED_TEAM_RUNNING)
        assert not sm.can_transition(LoopPhase.COMPLETE)


class TestConvergence:
    def test_max_iterations(self) -> None:
        config = RunConfig(max_iterations=2)
        cc = ConvergenceChecker(config)
        cc.record_iteration(FindingDelta(new_findings=["f1"]))
        assert not cc.should_stop()[0]
        cc.record_iteration(FindingDelta(new_findings=["f2"]))
        stop, reason = cc.should_stop()
        assert stop
        assert "Max iterations" in reason

    def test_convergence_threshold(self) -> None:
        config = RunConfig(max_iterations=10, convergence_threshold=2)
        cc = ConvergenceChecker(config)
        cc.record_iteration(FindingDelta(new_findings=["f1"]))
        cc.record_iteration(FindingDelta())  # empty
        assert not cc.should_stop()[0]
        cc.record_iteration(FindingDelta())  # empty again
        stop, reason = cc.should_stop()
        assert stop
        assert "Converged" in reason

    def test_new_finding_resets_convergence(self) -> None:
        config = RunConfig(max_iterations=10, convergence_threshold=2)
        cc = ConvergenceChecker(config)
        cc.record_iteration(FindingDelta())
        cc.record_iteration(FindingDelta(new_findings=["f1"]))  # resets
        cc.record_iteration(FindingDelta())
        assert not cc.should_stop()[0]  # only 1 empty, threshold is 2


class TestEventEmitter:
    async def test_emit_and_history(self) -> None:
        emitter = EventEmitter("run-1")
        await emitter.emit(EventType.RUN_STARTED, message="Started")
        assert len(emitter.history) == 1
        assert emitter.history[0].event_type == EventType.RUN_STARTED

    async def test_subscriber_receives_events(self) -> None:
        emitter = EventEmitter("run-1")
        queue = emitter.subscribe()
        await emitter.emit(EventType.RUN_STARTED)
        event = await asyncio.wait_for(queue.get(), timeout=1.0)
        assert event.event_type == EventType.RUN_STARTED

    async def test_unsubscribe(self) -> None:
        emitter = EventEmitter("run-1")
        queue = emitter.subscribe()
        emitter.unsubscribe(queue)
        await emitter.emit(EventType.RUN_STARTED)
        assert queue.empty()


class TestInteraction:
    def test_send_to_agent(self) -> None:
        handler = InteractionHandler()
        msg = handler.send_to_agent("red_team", "Focus on auth")
        assert msg.sender == "human"
        assert msg.recipient == "red_team"
        assert len(handler.messages) == 1

    def test_get_pending_messages(self) -> None:
        handler = InteractionHandler()
        handler.send_to_agent("red_team", "msg1")
        handler.send_to_agent("ciso", "msg2")
        pending = handler.get_pending_messages_for("red_team")
        assert len(pending) == 1
        assert pending[0].content == "msg1"

    async def test_wait_timeout(self) -> None:
        handler = InteractionHandler(timeout_seconds=1)
        result = await handler.wait_for_human_input(timeout=0.1)
        assert result is None

    async def test_wait_receives_message(self) -> None:
        handler = InteractionHandler()

        async def send_later():
            await asyncio.sleep(0.1)
            handler.send_to_agent("red_team", "hello")

        asyncio.create_task(send_later())
        result = await handler.wait_for_human_input(timeout=2)
        assert result is not None
        assert result.content == "hello"
