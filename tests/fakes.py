"""A fake model so tests need no llama.cpp runtime, no model download and no internet."""
from lead_agent.agent import LeadAgent
from lead_agent.config import Settings
from lead_agent.model.contract import ModelUnavailableError


class FakeBackend:
    """Returns the scripted replies in order. An Exception in the list is raised."""

    def __init__(self, replies=None):
        self.replies = list(replies or [])
        self.calls = []

    def generate(self, messages):
        self.calls.append(messages)
        reply = self.replies.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    def warm_up(self):
        pass

    def is_ready(self):
        return True


def make_agent(replies=None, **settings_overrides):
    settings = Settings(_env_file=None, business_name="Acme Software", **settings_overrides)
    backend = FakeBackend(replies)
    return LeadAgent(settings, backend), backend


def lead_line(**overrides):
    import json
    data = {"business_type": "retail", "name": "Sara", "company": "Acme",
            "contact": "sara@acme.com",
            "need": "a CRM system for our 20 sales staff", "budget": "$5000",
            "timeline": "within a month", "timeline_urgency": "within_1_month",
            "budget_clarity": "clear_amount", "summary": "Sara wants a CRM for 20 users."}
    data.update(overrides)
    return "LEAD_JSON: " + json.dumps(data)


FIRST_MESSAGE = ("I'm Sara from Acme, a retail business. We need a CRM for our sales "
                 "staff. Budget is $5000, within a month. sara@acme.com")
DOWN = ModelUnavailableError("down")
