# AnnoPilot (working title)

AI-assisted image annotation platform. Model-agnostic, CPU-friendly, one-command deploy, with a reproducible benchmark that measures how much annotation effort the AI saves.

> Status: early development (skeleton). See `docs/` for the plan.

## Quick start

Requirements: Docker with Compose v2.

```bash
docker compose up --build
```

Then open http://localhost:8080. The API health check is at http://localhost:8080/api/healthz.

## Development

```bash
make api-test     # backend tests
make web-build    # frontend build
make lint         # ruff
make up           # docker compose up --build
```

## Repository layout

| Path | Purpose |
|---|---|
| `apps/api` | FastAPI backend |
| `apps/web` | React + TypeScript frontend |
| `packages/` | Model adapters, formats, quality checks, benchmark (added step by step) |
| `training/` | Fine-tuning scripts and notebooks |
| `eval/` | Scripts that regenerate every number in the report |
| `scripts/` | Dataset preparation helpers |
| `docs/` | Documentation |

## License

Apache-2.0. Third-party models, libraries and datasets are listed in `THIRD_PARTY.md`.
