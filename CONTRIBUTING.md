# Contributing

Thanks for your interest. This project is in early development.

## Setup

```bash
git clone <repo-url>
cd annopilot
pip install -e "apps/api[dev]"
pre-commit install
make api-test
```

## Workflow

1. Open an issue describing the change.
2. Create a branch, make small focused commits.
3. Run `make lint` and `make api-test` before opening a pull request.
4. Add or update tests and documentation with your change.

## Adding a model backend

Model adapters implement the interface in `packages/backends` (documented once the interface lands). New models must have a license compatible with Apache-2.0 and be listed in `THIRD_PARTY.md`.
