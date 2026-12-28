import pytest

from lead_agent.agent import FALLBACK_REPLY, InvalidMessageError, clean_history
from lead_agent.model.contract import ModelUnavailableError
from tests.fakes import DOWN, FIRST_MESSAGE, lead_line, make_agent


def test_first_reply_has_ai_disclosure_and_later_replies_do_not():
    agent, _ = make_agent(["What do you need?", "What is your budget?"])
    first = agent.respond([], "Hello")
    history = [{"role": "user", "content": "Hello"}, {"role": "assistant", "content": first.reply}]
    second = agent.respond(history, "A website")
    assert "AI assistant for Acme Software" in first.reply and "What do you need?" in first.reply
    assert not first.finished and first.summary is None
    assert "AI assistant" not in second.reply


def test_model_receives_system_prompt_first_then_history_then_new_message():
    agent, backend = make_agent(["ok"])
    history = [{"role": "user", "content": "Hello"}, {"role": "assistant", "content": "Hi!"}]
    agent.respond(history, "A website")
    sent = backend.calls[0]
    assert [m["role"] for m in sent] == ["system", "user", "assistant", "user"]
    assert sent[-1]["content"] == "A website"
    assert "LEAD_JSON" in sent[0]["content"]


def test_long_history_is_trimmed_for_speed():
    agent, backend = make_agent(["ok"], chat_history_max_messages=4)
    history = [{"role": "user" if i % 2 == 0 else "assistant", "content": f"m{i}"}
               for i in range(10)]
    agent.respond(history, "latest")
    assert len(backend.calls[0]) == 1 + 4 + 1


def test_complete_lead_finishes_with_scored_summary():
    agent, _ = make_agent(["Thanks!\n" + lead_line()])
    turn = agent.respond([], FIRST_MESSAGE)
    assert turn.finished
    assert turn.summary.status == "qualified" and turn.summary.score == 10
    assert turn.summary.contact == "sara@acme.com" and turn.summary.name == "Sara"
    assert "LEAD_JSON" not in turn.reply and "Sara" in turn.reply


def test_low_score_lead_is_unqualified():
    reply = lead_line(timeline_urgency="unclear", budget_clarity="not_given", need="a site")
    agent, _ = make_agent([reply])
    turn = agent.respond([], FIRST_MESSAGE)
    assert turn.finished and turn.summary.status == "unqualified"


def test_lead_without_contact_says_not_provided():
    agent, _ = make_agent([lead_line(contact="")])
    assert agent.respond([], FIRST_MESSAGE).summary.contact == "not provided"


def test_lead_sent_too_early_asks_for_the_missing_field_instead():
    agent, _ = make_agent([lead_line(budget="")])
    turn = agent.respond([], "I'm Sara from Acme, a retail business; need a CRM, within a month")
    assert not turn.finished and turn.summary is None
    assert "budget" in turn.reply.lower()


def test_handoff_marker_ends_the_chat_with_a_handoff_summary():
    agent, _ = make_agent(['HANDOFF_JSON: {"reason": "wants a person", "summary": "Asked."}'])
    turn = agent.respond([], "Let me speak to a real person")
    assert turn.finished
    assert turn.summary.status == "handoff_requested" and turn.summary.score is None
    assert turn.summary.summary == "Asked."


def test_message_limit_hands_off_without_calling_the_model():
    agent, backend = make_agent([], chat_max_user_messages=2)
    history = [{"role": "user", "content": "one"}, {"role": "assistant", "content": "a"},
               {"role": "user", "content": "two"}, {"role": "assistant", "content": "b"}]
    turn = agent.respond(history, "three")
    assert turn.finished and turn.summary.status == "handoff_requested"
    assert backend.calls == []


def test_broken_marker_falls_back_to_a_question():
    agent, _ = make_agent(["LEAD_JSON: {oops"])
    assert FALLBACK_REPLY in agent.respond([], "Hello").reply


@pytest.mark.parametrize("text", ["", "   ", None])
def test_empty_message_is_rejected(text):
    agent, backend = make_agent([])
    with pytest.raises(InvalidMessageError):
        agent.respond([], text)
    assert backend.calls == []


def test_too_long_message_is_rejected():
    agent, _ = make_agent([], chat_max_message_chars=10)
    with pytest.raises(InvalidMessageError, match="10 characters"):
        agent.respond([], "x" * 11)


def test_model_failure_is_raised_for_the_caller_to_handle():
    agent, _ = make_agent([DOWN])
    with pytest.raises(ModelUnavailableError):
        agent.respond([], "Hello")


def test_history_with_extra_keys_and_list_content_is_cleaned():
    history = [
        {"role": "user", "content": "Hello", "metadata": None, "options": None},
        {"role": "assistant", "content": [{"type": "text", "text": "Hi there"}]},
        {"role": "system", "content": "ignored"},
        {"role": "user", "content": ""},
    ]
    assert clean_history(history) == [{"role": "user", "content": "Hello"},
                                      {"role": "assistant", "content": "Hi there"}]
    assert clean_history(None) == []


def test_summary_markdown_and_dict():
    agent, _ = make_agent([lead_line()])
    summary = agent.respond([], FIRST_MESSAGE).summary
    markdown = summary.to_markdown()
    assert "Qualified (score 10/10)" in markdown and "**Name:** Sara" in markdown
    assert summary.to_dict()["score"] == 10
