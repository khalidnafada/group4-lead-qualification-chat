"""Focused unit and smoke tests for conversation history and error handling.

All tests use mock responders and simulated failures; no AI model is downloaded
or loaded.
"""

from __future__ import annotations

import socket
import sys
from pathlib import Path

import gradio as gr
import pytest

# Ensure repository root is importable regardless of how pytest is invoked.
ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from gradio_app import create_app, process_chat_turn  # noqa: E402
from chat_service import (  # noqa: E402
    CONNECTION_ERROR_MESSAGE,
    EMPTY_INPUT_MESSAGE,
    GENERIC_ERROR_MESSAGE,
    INVALID_RESPONSE_MESSAGE,
    TIMEOUT_ERROR_MESSAGE,
    Message,
    handle_user_message,
    mock_responder,
    reset_conversation,
    retry_last_message,
)


def _echo_responder(message: str, history: list[Message]) -> str:
    return f"Echo ({len(history)} prior): {message}"


class TestConversationHistory:
    def test_first_successful_conversation(self):
        history, cleared_input, error_msg, pending = handle_user_message(
            "Hello, I need a CRM solution.",
            [],
            _echo_responder,
        )

        assert history == [
            {"role": "user", "content": "Hello, I need a CRM solution."},
            {"role": "assistant", "content": "Echo (0 prior): Hello, I need a CRM solution."},
        ]
        assert cleared_input == ""
        assert error_msg == ""
        assert pending is None

    def test_multiple_consecutive_messages_and_ordering(self):
        history: list[Message] = []
        prompts = [
            "We need better sales tracking.",
            "Our budget is around $10,000.",
            "We want to launch next quarter.",
        ]

        for prompt in prompts:
            history, cleared_input, error_msg, pending = handle_user_message(
                prompt,
                history,
                _echo_responder,
            )
            assert cleared_input == ""
            assert error_msg == ""
            assert pending is None

        assert len(history) == 6
        assert [m["role"] for m in history] == [
            "user",
            "assistant",
            "user",
            "assistant",
            "user",
            "assistant",
        ]
        assert history[0]["content"] == prompts[0]
        assert history[2]["content"] == prompts[1]
        assert history[4]["content"] == prompts[2]
        assert history[1]["content"] == f"Echo (0 prior): {prompts[0]}"
        assert history[3]["content"] == f"Echo (2 prior): {prompts[1]}"
        assert history[5]["content"] == f"Echo (4 prior): {prompts[2]}"

    def test_does_not_mutate_previous_history_list(self):
        original: list[Message] = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello!"},
        ]
        snapshot = [dict(m) for m in original]

        updated, _, error_msg, _ = handle_user_message(
            "Tell me more.",
            original,
            _echo_responder,
        )

        assert error_msg == ""
        assert original == snapshot
        assert len(updated) == 4

    def test_responder_cannot_mutate_passed_history(self):
        def mutating_responder(message: str, history: list[Message]) -> str:
            history.clear()
            return f"Reply to: {message}"

        initial: list[Message] = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": "First reply"},
        ]
        updated, _, error_msg, _ = handle_user_message(
            "Second",
            initial,
            mutating_responder,
        )

        assert error_msg == ""
        assert len(updated) == 4
        assert updated[0]["content"] == "First"
        assert updated[2]["content"] == "Second"

    def test_reset_conversation_clears_state(self):
        history, cleared_input, error_msg, pending = reset_conversation()
        assert history == []
        assert cleared_input == ""
        assert error_msg == ""
        assert pending is None

    def test_mock_responder_returns_non_empty_string(self):
        reply = mock_responder("Hello", [])
        assert isinstance(reply, str)
        assert "Mock reply #1" in reply

    def test_gradio6_content_block_history_is_preserved(self):
        """Regression test: Gradio 6 Chatbot.preprocess returns list-of-blocks content."""
        cb = gr.Chatbot()
        history: list = []
        prompts = ["First message", "Second message", "Third message"]

        for prompt in prompts:
            # Simulate Gradio 6 browser -> Python round-trip on the Chatbot input.
            if history:
                history = cb.preprocess(cb.postprocess(history))
            history, cleared_input, error_msg, pending = handle_user_message(
                prompt,
                history,
                _echo_responder,
            )
            assert cleared_input == ""
            assert error_msg == ""
            assert pending is None

        assert len(history) == 6
        assert [m["role"] for m in history] == [
            "user",
            "assistant",
            "user",
            "assistant",
            "user",
            "assistant",
        ]
        assert history[0]["content"] == "First message"
        assert history[1]["content"] == "Echo (0 prior): First message"
        assert history[2]["content"] == "Second message"
        assert history[3]["content"] == "Echo (2 prior): Second message"
        assert history[4]["content"] == "Third message"
        assert history[5]["content"] == "Echo (4 prior): Third message"

    def test_gradio6_content_block_history_preserved_on_error(self):
        gradio6_history = [
            {
                "role": "user",
                "content": [{"type": "text", "text": "Hello"}],
                "metadata": None,
                "options": None,
            },
            {
                "role": "assistant",
                "content": [{"type": "text", "text": "Hi there!"}],
                "metadata": None,
                "options": None,
            },
        ]

        def failing(message: str, history: list[Message]) -> str:
            raise RuntimeError("boom")

        history, _, error_msg, pending = handle_user_message(
            "Second message",
            gradio6_history,
            failing,
        )

        assert error_msg == GENERIC_ERROR_MESSAGE
        assert pending == "Second message"
        assert history == [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]


class TestInputValidation:
    @pytest.mark.parametrize("bad_input", ["", "   ", "\t\n  ", None])
    def test_empty_or_whitespace_input_preserves_history(self, bad_input):
        existing: list[Message] = [
            {"role": "user", "content": "Existing message"},
            {"role": "assistant", "content": "Existing reply"},
        ]
        called = False

        def should_not_be_called(message: str, history: list[Message]) -> str:
            nonlocal called
            called = True
            return "nope"

        history, cleared_input, error_msg, pending = handle_user_message(
            bad_input,
            existing,
            should_not_be_called,
        )

        assert called is False
        assert history == existing
        assert cleared_input == ""
        assert error_msg == EMPTY_INPUT_MESSAGE
        assert pending is None


class TestErrorHandling:
    def test_model_inference_exception_preserves_history_and_hides_details(self):
        existing: list[Message] = [
            {"role": "user", "content": "Question 1"},
            {"role": "assistant", "content": "Answer 1"},
        ]

        def failing_responder(message: str, history: list[Message]) -> str:
            raise RuntimeError("SECRET_API_KEY=sk-12345 internal traceback detail")

        history, cleared_input, error_msg, pending = handle_user_message(
            "Question 2",
            existing,
            failing_responder,
        )

        assert history == existing
        assert cleared_input == ""
        assert error_msg == GENERIC_ERROR_MESSAGE
        assert "sk-12345" not in error_msg
        assert "SECRET_API_KEY" not in error_msg
        assert "Traceback" not in error_msg
        assert pending == "Question 2"

    def test_connection_failure_preserves_history(self):
        existing: list[Message] = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there!"},
        ]

        def conn_fail(message: str, history: list[Message]) -> str:
            raise ConnectionError("Connection refused to internal host 10.0.0.5")

        history, cleared_input, error_msg, pending = handle_user_message(
            "Are you still there?",
            existing,
            conn_fail,
        )

        assert history == existing
        assert cleared_input == ""
        assert error_msg == CONNECTION_ERROR_MESSAGE
        assert "10.0.0.5" not in error_msg
        assert pending == "Are you still there?"

    @pytest.mark.parametrize("exc_cls", [TimeoutError, socket.timeout])
    def test_timeout_failure_preserves_history(self, exc_cls):
        existing: list[Message] = [
            {"role": "user", "content": "First"},
            {"role": "assistant", "content": "First reply"},
        ]

        def timeout_fail(message: str, history: list[Message]) -> str:
            raise exc_cls("Upstream request timed out after 30s")

        history, cleared_input, error_msg, pending = handle_user_message(
            "Second",
            existing,
            timeout_fail,
        )

        assert history == existing
        assert cleared_input == ""
        assert error_msg == TIMEOUT_ERROR_MESSAGE
        assert pending == "Second"

    @pytest.mark.parametrize("bad_response", ["", "   ", None])
    def test_invalid_or_empty_model_response_preserves_history(self, bad_response):
        existing: list[Message] = [
            {"role": "user", "content": "Hi"},
            {"role": "assistant", "content": "Hello"},
        ]

        def empty_responder(message: str, history: list[Message]) -> str:
            return bad_response  # type: ignore[return-value]

        history, cleared_input, error_msg, pending = handle_user_message(
            "Next question",
            existing,
            empty_responder,
        )

        assert history == existing
        assert cleared_input == ""
        assert error_msg == INVALID_RESPONSE_MESSAGE
        assert pending == "Next question"

    def test_first_message_failure_keeps_empty_history(self):
        def failing(message: str, history: list[Message]) -> str:
            raise RuntimeError("Model unavailable")

        history, cleared_input, error_msg, pending = handle_user_message(
            "Hello?",
            [],
            failing,
        )

        assert history == []
        assert cleared_input == ""
        assert error_msg == GENERIC_ERROR_MESSAGE
        assert pending == "Hello?"

    def test_retry_after_failure_appends_in_order(self):
        existing: list[Message] = [
            {"role": "user", "content": "Initial"},
            {"role": "assistant", "content": "Initial reply"},
        ]

        def failing(message: str, history: list[Message]) -> str:
            raise ConnectionError("Temporary outage")

        history_after_fail, _, error_msg, pending = handle_user_message(
            "Budget is $5k",
            existing,
            failing,
        )
        assert history_after_fail == existing
        assert error_msg == CONNECTION_ERROR_MESSAGE
        assert pending == "Budget is $5k"

        history_after_retry, cleared_input, retry_error, new_pending = retry_last_message(
            pending,
            history_after_fail,
            _echo_responder,
        )
        assert cleared_input == ""
        assert retry_error == ""
        assert new_pending is None
        assert history_after_retry == [
            {"role": "user", "content": "Initial"},
            {"role": "assistant", "content": "Initial reply"},
            {"role": "user", "content": "Budget is $5k"},
            {"role": "assistant", "content": "Echo (2 prior): Budget is $5k"},
        ]

    def test_retry_without_pending_message_is_noop(self):
        existing: list[Message] = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi"},
        ]
        history, cleared_input, error_msg, pending = retry_last_message(
            None,
            existing,
            _echo_responder,
        )
        assert history == existing
        assert cleared_input == ""
        assert error_msg == ""
        assert pending is None

    def test_auto_retry_succeeds_on_transient_error(self):
        attempts = 0

        def flaky(message: str, history: list[Message]) -> str:
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise TimeoutError("transient timeout")
            return f"Recovered: {message}"

        history, _, error_msg, pending = handle_user_message(
            "Ping",
            [],
            flaky,
            max_retries=1,
        )
        assert attempts == 2
        assert error_msg == ""
        assert pending is None
        assert history == [
            {"role": "user", "content": "Ping"},
            {"role": "assistant", "content": "Recovered: Ping"},
        ]

    def test_auto_retry_does_not_retry_non_transient_error(self):
        attempts = 0

        def non_transient(message: str, history: list[Message]) -> str:
            nonlocal attempts
            attempts += 1
            raise ValueError("bad prompt")

        history, _, error_msg, pending = handle_user_message(
            "Ping",
            [],
            non_transient,
            max_retries=2,
        )
        assert attempts == 1
        assert error_msg == GENERIC_ERROR_MESSAGE
        assert pending == "Ping"
        assert history == []


class TestGradioAppSmoke:
    def test_create_app_returns_blocks_without_launching(self):
        demo = create_app()
        assert isinstance(demo, gr.Blocks)

    def test_chat_turn_returns_handoff_summary_when_lead_is_complete(self):
        from tests.fakes import FIRST_MESSAGE, lead_line, make_agent

        agent, _ = make_agent([lead_line()])
        history, cleared, summary, status = process_chat_turn(FIRST_MESSAGE, [], agent)

        assert len(history) == 2
        assert cleared == "" and status == ""
        assert "Business type" in summary and "retail" in summary
