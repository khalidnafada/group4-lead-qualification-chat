from lead_agent.agent import LeadAgent
from lead_agent.config import Settings
from lead_agent.diagnostics import run_check
from lead_agent.model.stub_backend import StubBackend
from tests.fakes import DOWN, make_agent


def stub_agent():
    return LeadAgent(Settings(_env_file=None), StubBackend())


def talk(agent, texts):
    history, turn = [], None
    for text in texts:
        turn = agent.respond(history, text)
        history += [{"role": "user", "content": text}, {"role": "assistant", "content": turn.reply}]
    return turn


def test_stub_runs_the_whole_flow_to_a_summary():
    turn = talk(stub_agent(), ["I run a retail business", "a CRM for our 20 sales staff", "$5000",
                               "within a month"])
    assert turn.finished and turn.summary.business_type == "I run a retail business"
    assert turn.summary.status == "qualified" and turn.summary.score == 10


def test_stub_ignores_initial_greeting_before_collecting_business_type():
    agent = stub_agent()
    first = agent.respond([], "Hello")
    history = [{"role": "user", "content": "Hello"},
               {"role": "assistant", "content": first.reply}]

    next_turn = agent.respond(history, "I run a retail business")

    assert "looking for help" in next_turn.reply


def test_stub_asks_the_questions_in_order():
    agent = stub_agent()
    first = agent.respond([], "Hello")
    assert "business" in first.reply.lower() and not first.finished


def test_stub_handoff():
    turn = talk(stub_agent(), ["Hello", "I want to speak to a real person"])
    assert turn.finished and turn.summary.status == "handoff_requested"


def test_run_check_reports_reply_errors_and_rejections():
    ok, _ = make_agent(["Hi there"])
    assert "Hi there" in run_check(ok, "Hello")
    broken, _ = make_agent([DOWN])
    assert run_check(broken, "Hello").startswith("MODEL ERROR")
    assert run_check(ok, "   ").startswith("Message rejected")
