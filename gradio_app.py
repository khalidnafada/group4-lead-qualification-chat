"""Chat-style Gradio UI where the model leads the lead-qualification conversation."""
from __future__ import annotations

import os

import gradio as gr

from lead_agent.agent import InvalidMessageError, create_agent
from lead_agent.config import get_settings
from lead_agent.model.contract import ModelUnavailableError

# One agent for the whole app, so the model is loaded only once.
AGENT = create_agent(get_settings())

WELCOME = (f"👋 Hello! I'm the virtual assistant for {get_settings().business_name}. "
           "May I have your name, please?")


def welcome_chat():
    return [{"role": "assistant", "content": WELCOME}]


def show_user(message, chat):
    """Show the customer's message at once, before the bot replies."""
    message = (message or "").strip()
    if not message:
        return chat, "", ""
    return chat + [{"role": "user", "content": message}], "", message


def bot_reply(pending, chat, history):
    """history is our own plain-text copy; Gradio 6 changes the chatbot's content format."""
    if not pending:
        return chat, history, gr.update(), gr.update()
    finished = False
    try:
        turn = AGENT.respond(history, pending)
        reply, finished = turn.reply, turn.finished
        history = history + [{"role": "user", "content": pending},
                             {"role": "assistant", "content": reply}]
        if finished and turn.summary and turn.summary.status != "handoff_requested":
            reply = f"{reply}\n\n{turn.summary.to_markdown()}"
    except InvalidMessageError as exc:
        reply = f"⚠️ {exc}"
    except ModelUnavailableError as exc:
        reply = f"⚠️ {exc}"
    except Exception as exc:  # keep the chat alive; details go to the terminal
        print(f"Chat error: {exc!r}")
        reply = "⚠️ Sorry, something went wrong. Please try again."

    chat = chat + [{"role": "assistant", "content": reply}]
    box = gr.update(interactive=not finished,
                    placeholder="Chat ended. Tap New chat." if finished else "Type a message")
    return chat, history, box, gr.update(interactive=not finished)


def new_chat():
    return (welcome_chat(), welcome_chat(), "",
            gr.update(value="", interactive=True, placeholder="Type a message"),
            gr.update(interactive=True))


THEME = gr.themes.Soft(primary_hue="purple", neutral_hue="slate")

CSS = """
:root, .dark { --brand:#6d28d9; --brand2:#9333ea; }
body, .gradio-container { background:#f3effb !important; }
.gradio-container { max-width:560px !important; margin:0 auto !important; padding:10px !important; }
footer { display:none !important; }
#chat .icon-button-wrapper { display:none !important; }
#app { gap:0 !important; background:#fff; border-radius:18px; overflow:hidden;
       box-shadow:0 10px 35px rgba(76,29,149,.18); }
#topbar { background:linear-gradient(120deg,var(--brand),var(--brand2)); padding:12px 16px; }
.head { display:flex; align-items:center; gap:12px; }
.avatar { width:42px; height:42px; border-radius:50%; background:#fff; display:flex;
          align-items:center; justify-content:center; font-size:22px; }
.head b { color:#fff; font-size:17px; display:block; }
.head span { color:#e9d5ff; font-size:13px; }
#chat { background-color:#f6f1ff !important; border:0 !important; border-radius:0 !important;
        background-image:radial-gradient(#ddd0f7 1px, transparent 1px) !important;
        background-size:18px 18px !important; }
#chat .bubble-wrap, #chat .message-wrap { background:transparent !important; }
#chat .user-row .message, #chat .user-row .message * { color:#fff !important; }
#chat .user-row .flex-wrap > .message, #chat .user-row .message.user {
    background:var(--brand) !important; border:0 !important;
    border-radius:16px 16px 4px 16px !important; }
#chat .bot-row .flex-wrap > .message, #chat .bot-row .message.bot {
    background:#fff !important; border:0 !important; color:#1f1537 !important;
    border-radius:16px 16px 16px 4px !important; box-shadow:0 1px 3px rgba(0,0,0,.12); }
#chat .bot-row .message * { color:#1f1537 !important; }
#chat .user-row .message button, #chat .bot-row .message button {
    background:transparent !important; box-shadow:none !important; }
#inputbar { padding:10px; background:#fff; align-items:center; flex-wrap:nowrap !important; }
#msg, #msg .block { border:0 !important; box-shadow:none !important;
    background:transparent !important; }
#msg textarea { border-radius:24px !important; background:#f3effb !important;
    color:#1f1537 !important;
                padding:12px 16px !important; border:1px solid #ddd0f7 !important; }
#send { min-width:48px !important; max-width:48px; height:48px; border-radius:50% !important;
        background:var(--brand) !important; color:#fff !important; font-size:20px;
    padding:0 !important; }
#reset { border:0 !important; border-radius:0 !important; background:#fff !important;
         color:var(--brand) !important; font-weight:600; }
"""

HEADER = """<div class="head"><div class="avatar">💬</div>
<div><b>Sales Assistant</b><span>● Online</span></div></div>"""


def build_ui():
    with gr.Blocks(title="Sales Assistant") as demo:
        history = gr.State(welcome_chat())
        pending = gr.State("")
        with gr.Column(elem_id="app"):
            gr.HTML(HEADER, elem_id="topbar", padding=False)
            chatbot = gr.Chatbot(value=welcome_chat(), elem_id="chat", height="62vh",
                                 show_label=False, buttons=[], layout="bubble")
            with gr.Row(elem_id="inputbar"):
                msg = gr.Textbox(placeholder="Type a message", show_label=False, elem_id="msg",
                                 container=False, max_lines=4, scale=8, autofocus=True)
                send = gr.Button("➤", elem_id="send", scale=0)
            reset = gr.Button("＋ New chat", elem_id="reset")

        for event in (msg.submit, send.click):
            event(show_user, [msg, chatbot], [chatbot, msg, pending]).then(
                bot_reply, [pending, chatbot, history], [chatbot, history, msg, send])
        reset.click(new_chat, outputs=[chatbot, history, pending, msg, send])
    return demo


if __name__ == "__main__":
    build_ui().launch(server_name="127.0.0.1",
                      server_port=int(os.environ.get("GRADIO_PORT", 7861)),
                      theme=THEME, css=CSS)
