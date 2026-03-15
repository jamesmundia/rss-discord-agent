# Contributing to rss-agent

Thanks for contributing.

## Development setup

1. Install prerequisites:
   - Python 3.11+
   - AWS CLI
   - AWS SAM CLI
2. Clone repo and install dev dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements-dev.txt
```

## Local checks

Run before opening a PR:

```bash
python3 -m compileall src
pytest -q
sam validate --template-file infra/template.yaml
sam build --template-file infra/template.yaml
```

## PR guidelines

1. Keep changes scoped and documented.
2. Update docs for user-facing behavior changes.
3. Include reproduction + verification steps in the PR description.
4. Avoid committing secrets, tokens, or local deploy configs.

## Areas to contribute

- Better feed discovery heuristics
- Ranking quality and evaluation harness
- Discord UX improvements (buttons/modals)
- Observability (structured logs, dashboards, alarms)
- Security hardening and auth options
