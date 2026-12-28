# Setup and validation

## Requirements

- Python 3.11
- Git
- Internet access and sufficient disk space for real-model mode

The default backend is `stub`, which does not download weights and is intended only for
development and tests. Real inference uses the quantized Phi-4-mini GGUF and requires
the configured `llama-cpp-python` runtime.

## Clone and install

```bash
git clone https://github.com/khalidnafada/group4-lead-qualification-chat.git
cd group4-lead-qualification-chat
git switch dev
python -m venv .venv
```

Activate the virtual environment:

```bash
# Linux or macOS
source .venv/bin/activate

# Windows PowerShell
.venv\Scripts\Activate.ps1
```

Install the project's declared development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

No `.env.example` file is required. The default configuration uses the stub backend.
For real model inference, set `LLM_BACKEND=llama_cpp` in the environment. Optionally
set `MODEL_PATH` to an existing GGUF file; otherwise the configured model file is
downloaded from Hugging Face on first inference. Do not commit credentials or model
weights.

## Run the applications

Run the Gradio UI:

```bash
# Stub mode is not the real AI model.
LLM_BACKEND=stub python gradio_app.py
```

On Windows PowerShell, set the variable first:

```powershell
$env:LLM_BACKEND = "stub"
python gradio_app.py
```

Use `LLM_BACKEND=llama_cpp` instead for actual model inference, after installing the
runtime and confirming the host has enough memory. The model loads lazily on the first
chat request.

Run the FastAPI service:

```bash
uvicorn app:app --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` to inspect and call the API. `POST /api/v1/chat`
starts a conversation; include the returned `conversation_id` to continue it. When
`finished` is true, the response includes the lead handoff summary.

## Run lightweight checks

```bash
python -m flake8 lead_agent tests scripts gradio_app.py app.py
python -m pytest
```

Tests use fake backends and should not download model weights. A successful stub test
does not validate actual Phi-4-mini generation or a deployed demo.
