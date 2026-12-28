# Contributing

## Branch and pull request workflow

1. Start from the latest `dev` branch and create a feature branch for each change.
2. Keep changes focused, add or update tests, and submit a pull request with base
   `dev`. Do not commit directly to shared branches.
3. Describe the change, link the relevant issue, and report the checks actually run.
   Never claim a test, model run, meeting, review, or deployment that did not happen.
4. A designated QA reviewer must inspect the changes, leave a genuine constructive
   review, request corrections when needed, and approve before a maintainer merges to
   `dev`. Authors must not approve their own pull requests.
5. Do not merge pull requests to `main`. The course tutor alone handles merges to
   `main`; submit reviewed work and any required integration request to the tutor.

## Local checks

Use Python 3.11 and follow [`SETUP.md`](SETUP.md). Before requesting review, run:

```bash
python -m flake8 lead_agent tests scripts gradio_app.py app.py
python -m pytest
```

Tests must use fake model backends and must not download model weights. Report any
check that cannot be run rather than marking it as passed.

## Model and repository safety

- Use the group's selected `microsoft/Phi-4-mini-instruct` model; do not add prohibited
  commercial model APIs.
- Do not commit `.env` files, credentials, downloaded model weights, or local data.
- Keep model loading lazy so tests and CI do not fetch large weights.
- Preserve the assignment scope: a pre-sales qualification chat and handoff summary.
  WhatsApp and CRM integrations are deferred.

## Review standards

Reviewers should check behavior, input validation, error handling, tests, and whether
documentation matches the code. Leave review comments on the pull request itself.
Never fabricate approval or backdate a review.
