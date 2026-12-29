# Contributing to Lead Qualification Chat

Thank you for your interest in contributing to Lead Qualification Chat! This document provides guidelines and instructions for contributing.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Development Setup](#development-setup)
- [Project Structure](#project-structure)
- [How to Run](#how-to-run)
- [How to Test](#how-to-test)
- [Coding Guidelines](#coding-guidelines)
- [Pull Request Process](#pull-request-process)

## Code of Conduct

Be respectful, inclusive, and constructive in all interactions.

## Development Setup

### Prerequisites

- Python 3.11+
- pip or uv package manager

### Installation

```bash
# Clone the repository
git clone <repository-url>
cd lead_qualification_chat

# Create virtual environment (optional but recommended)
python -m venv .venv
# Windows:
# .venv\Scripts\activate
# Linux/Mac:
# source .venv/bin/activate

# Install dependencies
pip install -e .[dev]  # or pip install -r requirements-dev.txt
```

## Project Structure

```
lead_qualification_chat/
├── lead_agent/           # Core agent logic
│   ├── agent.py          # Main LeadAgent class
│   ├── config.py         # Settings management
│   ├── qualify.py        # Three-question qualification
│   ├── storage.py        # SQLite storage
│   ├── leads/            # Lead extraction and scoring
│   └── model/            # Backend model interface
├── tests/                # Test suite
├── app.py                # FastAPI HTTP API
├── gradio_app.py         # Gradio Chat UI
└── pyproject.toml        # Project configuration
```

## How to Run

### Run the Gradio Chat UI

```bash
python gradio_app.py
```

Then open `http://127.0.0.1:3000/` in your browser.

### Run the FastAPI Backend

```bash
uvicorn app:app --reload --port 8000
```

Then open `http://127.0.0.1:8000/docs` for Swagger UI.

## How to Test

Run the test suite:

```bash
pytest -v
```

Run specific tests:

```bash
pytest tests/test_agent.py -v
pytest tests/test_extraction.py -v
pytest tests/test_api.py -v
```

Run coverage:

```bash
pytest --cov=lead_agent --cov-report=html
```

## Coding Guidelines

### Python Style

- Follow PEP 8 conventions
- Use type hints for all functions
- Docstrings in Google style:

```python
def process_message(message: str) -> str:
    """Process the input message.
    
    Args:
        message: The input message to process
        
    Returns:
        The processed message
        
    Raises:
        ValueError: If message is empty
    """
    if not message.strip():
        raise ValueError("Message cannot be empty")
    return message.strip()
```

### Git Commits

Write meaningful commit messages:

```
Add three-question qualification flow

Implement the qualify.py module with:
- Three-question interview flow
- Status tracking (stated/uncertain/missing)
- Auto-generated follow-up questions

Fixes #12
Co-Authored-By: Claude Opus 5.6 <noreply@anthropic.com>
```

### Branch Naming

Use descriptive branch names:

- `feature/add-whatsapp-integration`
- `fix/message-clear-bug`
- `docs/update-readme`
- `refactor/model-factory`

## Pull Request Process

1. **Fork** the repository
2. **Create** a feature branch from `main` (or `feature/backend` for backend work)
3. **Make** your changes following the coding guidelines
4. **Add** tests for new functionality
5. **Ensure** all tests pass: `pytest`
6. **Run** linting: `flake8 lead_agent tests`
7. **Commit** your changes with a clear message
8. **Push** to your fork
9. **Open** a pull request

### PR Requirements

- All tests must pass
- Code must pass linting (flake8)
- Include related documentation updates
- Reference any related issues

## Questions or Issues?

Open an issue on the repository's issue tracker with:
- A clear description of the problem
- Steps to reproduce (for bugs)
- Expected vs actual behavior