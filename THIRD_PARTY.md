# Third-party models, libraries and datasets

Everything else in this repository (backend, frontend, conformal labeling, evaluation code, study tooling) was written for this project. This file lists every external component that is used, with its role and license. Entries marked **verify** must be checked against the primary source before the report is submitted.

## Models

| Component | Role | License | Source |
|---|---|---|---|
| RF-DETR (Large; Small and Medium also trained) | Pretrained detector, fine-tuned by me on TACO | Apache-2.0 for the Nano to Large sizes (**verify** for the checkpoints) | https://github.com/roboflow/rf-detr |

| Segment Anything, base (`facebook/sam-vit-base`) | Pretrained promptable segmenter, used for **Click to box**: one click gives a point, the box of the best mask becomes the annotation; loaded through Hugging Face `transformers` in the model service (no hosted API) | Apache-2.0 (**verify** on the model card) | https://huggingface.co/facebook/sam-vit-base |
| OWLv2 (`google/owlv2-base-patch16-ensemble`) | Pretrained open-vocabulary detector, used zero-shot with the project's label names as text prompts; loaded through Hugging Face `transformers` and run in the model service (no hosted API) | Apache-2.0 (**verify** on the model card) | https://huggingface.co/google/owlv2-base-patch16-ensemble |

The fine-tuned weights are derived from the RF-DETR Large pretrained checkpoint (and, for the earlier lighter model, the Small checkpoint) and the TACO training images and annotations.

## Dataset

| Dataset | Use | License | Source |
|---|---|---|---|
| TACO (Trash Annotations in Context) | Fine-tuning, calibration, test set, user study images | Annotations CC BY 4.0; each image keeps the license given by its Flickr author (**verify**; per-image attribution in `data/taco/attribution.csv`) | http://tacodataset.org, https://github.com/pedropro/TACO |

The 60 TACO categories are merged into 9 classes by `scripts/prepare_taco.py`.

## Libraries

Backend: FastAPI, Pydantic, Uvicorn, SQLAlchemy, Alembic, psycopg, Pillow, httpx, python-multipart.
Model service: PyTorch (CPU), torchvision, Hugging Face transformers, NumPy, OpenCV and supervision (pulled in by RF-DETR).
Frontend: React, React Router, Konva, react-konva, Vite, TypeScript, Vitest.
Infrastructure: PostgreSQL, Redis, nginx, Docker.
Development: pytest, ruff.

Exact versions are pinned in `apps/api/pyproject.toml`, `apps/model/pyproject.toml` and `apps/web/package-lock.json`. All of these are open-source projects under permissive licenses (MIT, BSD, Apache-2.0, HPND, PostgreSQL license), except psycopg (LGPL-3.0, used unmodified as a library). **Verify** the Redis image license for the tag used in `docker-compose.yml`.

## Methods and references

- Vovk, V., Gammerman, A., Shafer, G. (2005). *Algorithmic Learning in a Random World.* Springer. (conformal prediction)
- Benjamini, Y., Hochberg, Y. (1995). Controlling the false discovery rate. *Journal of the Royal Statistical Society B*, 57(1), 289-300.
- Lin, T.-Y. et al. (2014). Microsoft COCO: Common Objects in Context. *ECCV.* (AP metric and COCO format)
- Proença, P. F., Simões, P. (2020). TACO: Trash Annotations in Context for Litter Detection. arXiv:2003.06975.
- Kirillov, A. et al. (2023). Segment Anything. *ICCV.* (SAM) (**verify** the exact citation)
- Minderer, M., Gritsenko, A., Houlsby, N. (2023). Scaling Open-Vocabulary Object Detection. *NeurIPS.* (OWLv2) (**verify** the exact citation)
- RF-DETR paper and repository: see the link above (**verify** the exact citation before submission).

The evaluation code in `apps/api/app/detection_metrics.py` is my own implementation of COCO-style AP; it was compared once with `pycocotools` on random data during development (not part of the test suite), and `pycocotools` is not a dependency.
