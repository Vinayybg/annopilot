# AnnoPilot

AI-assisted image annotation for object detection. Upload images, let a detector suggest boxes, correct them, and export a standard COCO dataset. The app also measures how well the assistance works: detection quality (mAP, IoU), how often auto-accepted boxes are wrong, and how much annotation time it saves.

Built for the SRH University Heidelberg *AI Vision* course. Everything in this repository was written for the project; third-party models, libraries and datasets are listed in [`THIRD_PARTY.md`](THIRD_PARTY.md).

## What it does

- **Projects, classes and images.** Upload images (duplicates are detected, EXIF rotation is handled), define label classes, draw bounding boxes in a browser editor with keyboard shortcuts.
- **Model suggestions.** A detector (RF-DETR Small, fine-tuned on the TACO litter dataset) proposes boxes. You accept, correct or reject each one. Overlapping suggestions for the same object are merged into one.
- **Auto-label with error control.** You choose a target error rate (for example 5%). The app labels confident boxes automatically, sends medium-confidence boxes to a review queue and leaves the rest to you. The confident set is chosen with conformal prediction and the Benjamini-Hochberg procedure, using a calibration set with known labels (see below).
- **Audit.** A random sample of auto-accepted boxes is checked by hand. The app reports the observed error with a 95% confidence interval and compares it with the target.
- **Effort meter.** Every action is logged. The app estimates the time saved compared with drawing every box by hand and says which numbers are measured and which are still assumed.
- **Export.** COCO JSON plus images in a zip, with a quality certificate (counts per class, auto-accepted share, audit result). Compact and annotations-only variants are available.
- **User study tooling.** `app.study` sets up a counterbalanced manual-versus-assisted study and analyses the logs.

## Quick start

Requirements: Docker with Compose v2, about 6 GB of disk, no GPU needed.

```bash
git clone <this repository>
cd annopilot
docker compose up --build
```

Open <http://localhost:8080>. The API health check is at <http://localhost:8080/api/healthz>.

### Model weights

The fine-tuned weights (127 MB) are not stored in Git. Pick one:

- **Automatic:** set `MODEL_CHECKPOINT_URL` (and optionally `MODEL_CHECKPOINT_SHA256`) before `docker compose up`. The model service downloads the file once into a cache volume and checks the hash.
- **Manual:** put the file at `data/spike/checkpoint_best_total.pth`.

Without weights everything except the suggestions still works; the model service then answers "No model loaded".

## Using the app

1. Create a project and open it. Add the classes you need, or click **Add the model's classes**.
2. Upload images (drag and drop).
3. Open an image. Drag to draw a box. Press **1 to 9** to set the class, **A / D** for the previous / next image.
4. Click **Suggest boxes** to get suggestions, or use **Run auto-label** on the project page for the whole project. In the editor, **Enter** accepts a suggestion, **Delete** rejects it, **N** jumps to the next image with unchecked suggestions.
5. Open the audit panel to check a sample of auto-accepted boxes, then use **Export**.

## Reproduce the evaluation

The numbers in the report come from these commands. They run inside the API container.

```bash
# 1. Prepare the TACO dataset (about 2.4 GB), create an empty project in the app, and import
#    the calibration and test splits with their reference labels (use your project's id)
python scripts/prepare_taco.py
python scripts/import_coco.py --project 2 --coco data/taco/taco_groups.json \
    --images data/taco/images --split calib --split test

# 2. Detection quality, conformal labeling, 300 random re-splits
docker compose exec api python -m app.evaluate --project 2

# 3. User study: create the projects, let participants work, then analyse
docker compose exec api python -m app.study setup --source 2 --participants 4
docker compose exec api python -m app.study analyze
```

Reports are written to `reports/` (`conformal_project2.md`, `study_results.md`).

### Results so far

Measured on 300 test images of TACO (896 objects) that were not used for training or calibration:

| Measure | Value |
|---|---|
| mAP@[.5:.95] | 0.299 |
| AP50 / AP75 | 0.392 / 0.320 |
| Mean IoU of matched boxes (score >= 0.3) | 0.884 |

Conformal labeling over 300 random calibration/test re-splits: the mean achieved error stays at or below the target (9.0% at a 10% target, 3.5% at 5%), but only a small share of objects can be auto-accepted at those levels (about 8% at 10%). The guarantee holds on average, not for every single run. The full tables and per-class results are in [`reports/conformal_project2.md`](reports/conformal_project2.md). The measured time saving comes from the user study and is reported in `reports/study_results.md`.

My own implementation of COCO AP gives the same values as `pycocotools` on random data (tested in `apps/api/tests/test_detection_metrics.py`).

## How it works

```
browser (React + TypeScript, Konva)
   |  /api
nginx ---- FastAPI backend ---- PostgreSQL (projects, images, annotations, event log)
              |
              +---- model service (RF-DETR Small, CPU) : POST /predict
```

- **Backend** (`apps/api`): FastAPI, SQLAlchemy 2, Alembic migrations. Every annotation change is appended to an event log; the effort meter, the audit and the user study read it.
- **Model service** (`apps/model`): wraps the detector behind a small HTTP API, so the model can be swapped without touching the backend.
- **Frontend** (`apps/web`): React 18, TypeScript, Vite, react-konva.

**Conformal labeling in short.** On a calibration set with known labels, each prediction is marked correct (same class, IoU >= 0.5 with a reference box) or wrong. For a new prediction with score *s*, the number of wrong calibration predictions that scored at least as high, divided by the number of calibration predictions, gives a p-value: a small p-value means a wrong prediction would rarely score this high. Predictions whose p-values pass the Benjamini-Hochberg procedure at level alpha are auto-accepted. On average, at most a fraction alpha of the accepted boxes are wrong. The code is in `apps/api/app/conformal.py`.

## Repository layout

| Path | Purpose |
|---|---|
| `apps/api` | FastAPI backend, evaluation (`evaluate.py`, `detection_metrics.py`) and study (`study.py`) code, tests |
| `apps/model` | Detector service |
| `apps/web` | Frontend |
| `scripts/` | Dataset preparation and import |
| `docker/` | Dockerfiles and nginx configuration |
| `reports/` | Generated evaluation reports |
| `docs/` | Notes |
| `PLAN.md` | Project plan |

## Development

```bash
make api-test     # backend tests
make web-build    # frontend build
make lint         # ruff
make up           # docker compose up --build
```

Tests also run in GitHub Actions on every push: ruff, API tests, web tests, web build and the Docker build.

## Limitations

- The detector is a small model trained on a small dataset (TACO has 1,500 images); `other` and `cigarette` are weak classes.
- Only bounding boxes are used in the editor and in the evaluation.
- Conformal guarantees assume the calibration images look like the images you label. If your images differ from the calibration set, the real error can be higher; use the audit.
- Time-saving numbers come from a small user study (four people) and should be read as descriptive, not as a significance test.

## License

Apache-2.0. See [`LICENSE`](LICENSE). Third-party components and their licenses are in [`THIRD_PARTY.md`](THIRD_PARTY.md).
