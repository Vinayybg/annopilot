# Third-party models, libraries and datasets

Every external component used by AnnoPilot is listed here with its license and citation. Licenses marked "verify" must be re-checked against the primary source before release.

## Models

| Component | Role | License | Source |
|---|---|---|---|
| D-FINE / RF-DETR | Detector (chosen after bake-off) | Apache-2.0 (verify size variant) | Official repositories |
| MobileSAM | Click-to-mask | Apache-2.0 (official repo) | ChaoningZhang/MobileSAM |
| SAM 2 | Mask propagation | Apache-2.0 | facebookresearch/sam2 |
| OWLv2 | Open-vocabulary detection | Apache-2.0 | google/owlv2 on Hugging Face |

## Libraries

Backend: FastAPI, Pydantic, SQLAlchemy, Alembic, psycopg, Pillow, Uvicorn.
Frontend: React, Vite, TypeScript.
Infrastructure: PostgreSQL, Redis, nginx, Docker.

Versions are pinned in `apps/api/pyproject.toml` and `apps/web/package-lock.json`.

## Datasets

To be filled in once the dataset is chosen (candidate: Open Images V7 subset; annotations CC BY 4.0, images CC BY 2.0 with per-image attribution).
