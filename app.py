"""HTTP API entry point for the lead-qualification backend."""
from contextlib import asynccontextmanager
from threading import Lock
from typing import Any
from uuid import uuid4

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

from lead_agent import InvalidMessageError, ModelUnavailableError, create_agent
from lead_agent.config import get_settings
from lead_agent.storage import ChatStore

CLOSED_REPLY = "Thanks, our team has your details and will follow up with you."
# One chat turn at a time: the local model cannot safely answer two requests at once.
chat_lock = Lock()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Lazy model loading: the GGUF loads on the first request that needs it.
    app.state.agent = create_agent(get_settings())
    app.state.store = ChatStore(get_settings().database_path)
    yield


app = FastAPI(
    title="Lead Qualification API",
    description="Headless backend using Phi-4-mini-instruct through llama.cpp.",
    version="1.0.0",
    lifespan=lifespan,
)


class ChatRequest(BaseModel):
    model_config = {"json_schema_extra": {"example": {"message": "Hello"}}}

    message: str = Field(min_length=1, max_length=1000)
    # Leave out to start a new chat. Send it back to continue.
    conversation_id: str | None = Field(default=None, min_length=1, max_length=100)


class ChatResponse(BaseModel):
    conversation_id: str
    reply: str
    finished: bool
    summary: dict[str, Any] | None = None


@app.get("/health")
def health():
    return {"status": "ok", "service": "lead-qualification-api"}


@app.get("/ready")
def readiness():
    return {"status": "ready", "model_loaded": app.state.agent.is_ready()}


@app.post("/api/v1/chat", response_model=ChatResponse)
def chat(request: ChatRequest):
    agent, store = app.state.agent, app.state.store
    conversation_id = request.conversation_id or str(uuid4())
    text = request.message.strip()

    with chat_lock:
        lead = store.get_lead(conversation_id)
        if lead is not None:  # already qualified or handed to a person
            store.save_turn(conversation_id, text, CLOSED_REPLY)
            return ChatResponse(conversation_id=conversation_id, reply=CLOSED_REPLY,
                                finished=True, summary=lead)
        try:
            turn = agent.respond(store.get_history(conversation_id), text)
        except InvalidMessageError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        except ModelUnavailableError as exc:
            raise HTTPException(status_code=503,
                                detail="The language model is unavailable.") from exc
        summary = turn.summary.to_dict() if turn.summary else None
        store.save_turn(conversation_id, text, turn.reply, summary)

    return ChatResponse(conversation_id=conversation_id, reply=turn.reply,
                        finished=turn.finished, summary=summary)


@app.get("/api/v1/conversations/{conversation_id}")
def conversation(conversation_id: str):
    messages = app.state.store.get_history(conversation_id)
    if not messages:
        raise HTTPException(status_code=404, detail="Conversation not found.")
    return {"conversation_id": conversation_id, "messages": messages,
            "summary": app.state.store.get_lead(conversation_id)}


@app.get("/api/v1/leads")
def leads():
    return app.state.store.list_leads()
