"""Connects the model to the lead logic. Calling application code interacts with LeadAgent directly.

    agent = create_agent()
    turn = agent.respond(history, user_text)   # history = list of {"role", "content"}
    turn.reply      -> text to show in the chat
    turn.finished   -> True once the chat is over (lead saved or handed to a human)
    turn.summary    -> LeadSummary (only when finished)

The agent keeps no state: the caller owns and passes conversation history.
Errors the caller should handle: InvalidMessageError and ModelUnavailableError.
"""
import logging
import re
from dataclasses import dataclass

from lead_agent.config import Settings, get_settings
from lead_agent.leads.extraction import (HANDOFF_MARKER, LEAD_MARKER, compute_score,
                                         find_marker_json, validate_lead, visible_text)
from lead_agent.leads.fields import FOLLOW_UP_QUESTIONS
from lead_agent.leads.summary import (LeadSummary, build_handoff_summary,
                                      build_lead_summary)
from lead_agent.model.contract import ModelBackend
from lead_agent.model.factory import build_backend
from lead_agent.model.prompts import build_system_prompt

logger = logging.getLogger(__name__)

HANDOFF_REPLY = "Of course. I've asked a member of our team to follow up with you."
LIMIT_REPLY = ("Thanks for chatting! I've passed our conversation to a member of our "
               "sales team, who will follow up with you.")
FALLBACK_REPLY = "Sorry, I didn't catch that. Could you tell me a bit more about what you need?"


class InvalidMessageError(ValueError):
    """The message cannot be sent (empty or too long). str(error) is safe to show the user."""


@dataclass
class AgentTurn:
    reply: str
    finished: bool = False
    summary: LeadSummary | None = None


def _as_text(content) -> str:
    """Normalize a message supplied by calling application code."""
    if isinstance(content, str):
        return content
    if isinstance(content, list):
        parts = [p if isinstance(p, str) else p.get("text", "") for p in content
                 if isinstance(p, (str, dict))]
        return " ".join(parts)
    return ""


def clean_history(history) -> list[dict]:
    """Keep only user/assistant messages with text, as plain {"role", "content"} dicts."""
    cleaned = []
    for message in history or []:
        role, text = message.get("role"), _as_text(message.get("content")).strip()
        if role in ("user", "assistant") and text:
            cleaned.append({"role": role, "content": text})
    return cleaned


class LeadAgent:
    def __init__(self, settings: Settings, backend: ModelBackend):
        self._settings = settings
        self._backend = backend

    def warm_up(self) -> None:
        self._backend.warm_up()

    def is_ready(self) -> bool:
        return self._backend.is_ready()

    def respond(self, history: list[dict], user_text: str) -> AgentTurn:
        s = self._settings
        text = (user_text or "").strip()
        if not text:
            raise InvalidMessageError("Please type a message.")
        if len(text) > s.chat_max_message_chars:
            raise InvalidMessageError(
                f"Please keep your message under {s.chat_max_message_chars} characters.")

        history = clean_history(history)
        user_messages = [m["content"] for m in history if m["role"] == "user"] + [text]

        if len(user_messages) > s.chat_max_user_messages:
            summary = ("Conversation reached the message limit. Last messages: "
                       + " | ".join(user_messages[-3:]))
            turn = AgentTurn(LIMIT_REPLY, True, build_handoff_summary(summary))
        else:
            recent = history[-s.chat_history_max_messages:]
            # Drop the oldest messages if the text would not fit the model's context window.
            while recent and sum(len(m["content"]) for m in recent) > s.chat_history_max_chars:
                recent = recent[1:]
            messages = ([{"role": "system", "content": build_system_prompt(s)}]
                        + recent
                        + [{"role": "user", "content": text}])
            raw = self._backend.generate(messages)  # may raise ModelUnavailableError
            turn = self._interpret(raw, "\n".join(user_messages))

        if not any(m["role"] == "assistant" for m in history):
            turn.reply = f"Hi! I'm an AI assistant for {s.business_name}.\n\n{turn.reply}"
        return turn

    def _interpret(self, raw: str, all_user_text: str) -> AgentTurn:
        lead = find_marker_json(raw, LEAD_MARKER)
        if lead is not None:
            clean, missing = validate_lead(lead, all_user_text)
            if missing:
                # Called too early, or with placeholder/invented values: ask directly.
                logger.info("Lead rejected, missing: %s", missing)
                return AgentTurn(FOLLOW_UP_QUESTIONS[missing[0]])
            # The code, not the model, decides these two.
            if clean["company"].lower() == self._settings.business_name.lower():
                clean["company"] = ""
            months = re.search(r"(\d+)\s*month", clean["timeline"], re.I)
            if months:
                n = int(months.group(1))
                clean["timeline_urgency"] = (
                    "within_1_month" if n <= 1 else "within_3_months" if n <= 3 else "later")
            score = compute_score(clean["timeline_urgency"], clean["budget_clarity"],
                                  clean["need"])
            summary = build_lead_summary(clean, score, self._settings.lead_qualified_min_score)
            reply = (f"Thanks {clean['name']}! I've prepared a summary for our sales team, "
                     "and someone will follow up with you.")
            return AgentTurn(reply, True, summary)

        handoff = find_marker_json(raw, HANDOFF_MARKER)
        if handoff is not None:
            text = str(handoff.get("summary") or handoff.get("reason")
                       or "Asked to speak to a person.")
            return AgentTurn(HANDOFF_REPLY, True, build_handoff_summary(text))

        return AgentTurn(visible_text(raw) or FALLBACK_REPLY)


def create_agent(settings: Settings | None = None) -> LeadAgent:
    settings = settings or get_settings()
    return LeadAgent(settings, build_backend(settings))
