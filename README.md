# AnnoPilot

General-purpose, AI-assisted image annotation for object detection. Upload any kind of image, define your own labels, let a model suggest boxes, correct them, and export a standard dataset (COCO, YOLO or Pascal VOC). The app also measures how well the assistance works: detection quality (mAP, IoU), how often auto-accepted boxes are wrong, and how much annotation time it saves.

Built for the SRH University Heidelberg *AI Vision* course. Everything in this repository was written for the project; third-party models, libraries and datasets are listed in [`THIRD_PARTY.md`](THIRD_PARTY.md).

## What it does

- **Projects, labels and images.** Upload images of any domain (duplicates are detected, EXIF rotation is handled). Every project has its own label set that you define; no label is hard-coded. Draw bounding boxes in a browser editor with keyboard shortcuts.
- **Model suggestions for any labels.** Two models are built in, and the app picks one for you or you choose in a drop-down:
  - *Open-vocabulary detector* (OWLv2, used zero-shot): your label names are the text prompts, so it works on new image types and new classes without training.
  - *Trained specialist* (RF-DETR Large, fine-tuned on the TACO litter dataset; the earlier Small model is still available): more accurate on litter, but it only knows its nine litter classes.
  
  In **Auto** mode the specialist is used only when it knows every label of the project; otherwise the open-vocabulary model is used. You accept, correct or reject each suggestion. Overlapping suggestions for the same object are merged into one.
- **Auto-label with error control.** You choose a target error rate (for example 5%). The app labels confident boxes automatically, sends medium-confidence boxes to a review queue and leaves the rest to you. The confident set is chosen with conformal prediction and the Benjamini-Hochberg procedure, using a calibration set with known labels (see below). Calibration is done separately for each model and label set, because the models score on different scales.
- **Audit.** A random sample of auto-accepted boxes is checked by hand. The app reports the observed error with a 95% confidence interval and compares it with the target.
- **Effort meter.** Every action is logged. The app estimates the per-box effort saved compared with drawing every box by hand and says which numbers are measured and which are still assumed. It leaves out waiting for the model and the time to judge suggestions, so it is an estimate; in the user study assisted labeling was slower per image than manual labeling (see Limitations).
- **Click to box.** Click an object and Segment Anything (SAM, run locally) returns a tight box around it, for any label. Dragging still draws a box by hand.
- **Editor comforts.** Undo and redo (Ctrl+Z / Ctrl+Y) for every box action, a filmstrip of all images along the bottom, and a tooltip with label, status, source and confidence when you hover a box, a tool strip, display controls (brightness, contrast, box fill), a shortcuts list (press **?**) and a one-click **Accept ≥70%** for confident suggestions. The project page can search images by file name and show only those with suggestions waiting.
- **Home and Features pages.** The app opens on a home page with an animated demonstration, the measured results (misses included), the models available on this machine and recent projects. A Features page lists every feature and where to find it.
- **Dataset check.** One click looks for label problems before you export: labels with few boxes, a very lopsided label, tiny boxes, doubled boxes and images without boxes.
- **Export.** COCO JSON, YOLO (one normalised txt per image plus classes.txt) or Pascal VOC (one XML per image), each with the images in a zip. COCO also carries a quality certificate (counts per class, auto-accepted share, audit result); compact and annotations-only variants are available.
- **User study tooling.** `app.study` sets up a counterbalanced manual-versus-assisted study and analyses the logs.

## Screenshots

The editor, with the model and **Click to box** in the top bar, the labels on the left and the boxes on the right:

![Editor](docs/images/editor.png)

The project page of the Open Images project (120 images, 139 boxes, six labels the specialist does not know): labels, auto-label, and the audit with its 95% interval.

![Project page](docs/images/project.png)

Effort estimate and dataset check:

![Effort and dataset check](docs/images/project-checks.png)

## Quick start

Requirements: Docker with Compose v2, about 6 GB of disk, no GPU needed.

```bash
git clone <this repository>
cd annopilot
docker compose up --build
```

Open <http://localhost:8080>. The API health check is at <http://localhost:8080/api/healthz>.

### Model weights

**Click to box (Segment Anything).** In the editor, turn on **Click to box** (or press **B**), pick a class and click an object: the model service runs SAM (`facebook/sam-vit-base`, about 375 MB, downloaded on first use) with your click as the prompt and the tight box of the best mask becomes the annotation. Dragging still draws a box by hand. It works for any label, because the click, not the class name, tells the model what to box. Set `SEGMENT_MODEL` to another Hugging Face SAM id, or to an empty value to switch it off.

**Open-vocabulary model (OWLv2).** Downloaded from Hugging Face the first time it is used (about 600 MB) and kept in a cache volume. The first suggestion after a fresh start therefore takes a few minutes; later ones take about 7 seconds per image on a laptop CPU. Set `OPENVOCAB_MODEL` to another Hugging Face id to change the model, or to an empty value to switch it off.

**Specialist (RF-DETR).** The fine-tuned weights (135 MB, RF-DETR Large) are not stored in Git. They are downloaded automatically on first start from the Hugging Face repository set in `docker-compose.yml` and checked against a SHA-256 hash. Alternatively:

- **Other location:** set `MODEL_CHECKPOINT_URL` (and `MODEL_CHECKPOINT_SHA256`) before `docker compose up`.
- **Manual:** put the file at `data/spike/large/checkpoint_best_total.pth`.
- **Lighter model:** the earlier RF-DETR Small weights (127 MB, `Vinayybg/annopilot-rfdetr-small-taco`) are faster but 0.04 mAP lower; point `MODEL_CHECKPOINT_URL` and `MODEL_CHECKPOINT_SHA256` at them.

Without a network connection and without cached weights everything except the suggestions still works; the model service then reports that no model is loaded.

## Using the app

1. Create a project and open it. Type the labels you need (any words, for example `bottle`, `red car`, `crack`). The button **Add the specialist's labels** is optional.
2. Upload images (drag and drop). The home page (`/`) has a quick-start form; **Projects** in the top bar lists all projects.
3. Open an image. Drag to draw a box. Press **1 to 9** to set the class, **A / D** for the previous / next image.
4. Choose a model (or leave **Auto**) and click **Suggest boxes** to get suggestions, or use **Run auto-label** on the project page for the whole project. In the editor, **Enter** accepts a suggestion, **Delete** rejects it, **N** jumps to the next image with unchecked suggestions.
5. Turn on **Click to box** (or press **B**) to box an object with a single click (see Model weights for the model it uses).
6. On the project page, **Check dataset** looks for problems before you export: labels with few boxes, a very lopsided label, tiny boxes (a side under 8 px), pairs of same-label boxes overlapping 85% or more, and images with no boxes. Each finding links to the image. It counts only boxes that would be exported and uses plain geometry, so every finding can be checked by eye.
7. Open the audit panel to check a sample of auto-accepted boxes, then use **Export**. To train a model on the export, see [`docs/labels-to-model.md`](docs/labels-to-model.md).

## Reproduce the evaluation

The specialist weights were fine-tuned with `notebooks/train_rfdetr_taco.ipynb` (Kaggle, one T4 GPU; not part of the one-command workflow). The published weights are downloaded automatically, so training does not need to be repeated. The nine class names this checkpoint was trained on are configuration of the checkpoint (`MODEL_CLASSES` in `docker-compose.yml`), not code. The labels of every project are defined by the user, and the open-vocabulary model and the COCO generalist work with any label names.

The numbers in the report come from these commands. They run inside the API container.

```bash
# 1. Prepare the TACO dataset (about 2.4 GB), create an empty project in the app, and import
#    the calibration and test splits with their reference labels (use your project's id)
python scripts/prepare_taco.py
python scripts/import_coco.py --project 2 --coco data/taco/taco_groups.json \
    --images data/taco/images --split calib --split test

# 2. Detection quality, conformal labeling, 300 random re-splits
#    (trained specialist; then the open-vocabulary model, zero-shot, with the project's
#     label names as prompts)
docker compose exec api python -m app.evaluate --project 2
docker compose exec api python -m app.evaluate --project 2 --model open-vocab

# 3. Paired comparison of the two models on the same images (95% interval, resampling whole images)
docker compose exec api python -m app.compare_models --project 2 \
    --a /reports/pred_cache_project2.json --b /reports/pred_cache_project2_openvocab.json \
    --name-a specialist --name-b open-vocabulary

# 4. Second domain (Open Images V7, six classes the specialist does not know):
#    build the subset (needs data/oi_meta and the images CSV, see the script header),
#    import it into a new project, evaluate zero-shot
python scripts/prepare_oi.py
python scripts/import_coco.py --project 13 --coco data/oi/oi_subset.json \
    --images data/oi/images --split calib --split test
docker compose exec api python -m app.evaluate --project 13 --model open-vocab

# 5. User study: create the projects, let participants work, then analyse
docker compose exec api python -m app.study setup --source 2 --participants 4
docker compose exec api python -m app.study analyze
```

Reports are written to `reports/` (`conformal_project2.md`, `conformal_project2_openvocab.md`, `conformal_project13_openvocab.md`, `study_results.md`, `speed.md`, `audit_failures.md`, `per_class_taco.md`, `distractor_experiment.md`, `agreement_analysis.md`, `agreement_conformal.md`). `agreement_conformal.md` (made by `scripts/agreement_conformal.py`) repeats the conformal re-split experiment with the average of the Large and OWLv2 scores: at the 10% target it auto-accepts 15.5% instead of 12.4% of the objects at the same mean error, on average. `agreement_conformal_ci.md` (`scripts/agreement_conformal_ci.py`) shows that this gain is not reliable: at the 10% target the average score covers more in only 66% of the random re-splits and the range of the differences includes zero; at the 20% target it is better in 92% of the re-splits. `agreement_analysis.md` (made by `scripts/agreement_analysis.py` from `gt_project2.json`, written by `scripts/dump_ground_truth.py`) compares how well the Large score, the OWLv2 score and their average rank right boxes above wrong ones on the TACO test split; the average is slightly better (AUC +0.03 at score >= 0.3). `distractor_experiment.md` (made by `scripts/distractor_experiment.py`) tests whether extra look-alike labels remove audit errors; they do not (17.4% to 17.2%). `per_class_taco.md` (AP per class for Small, Large and OWLv2) is made by `scripts/per_class_table.py`; `audit_failures.md` is made by `scripts/audit_failures.py` (error rate per class and model score of the wrong boxes in the audit); `speed.md` by `scripts/benchmark_speed.py`.

### Results so far

Measured on 300 test images of TACO (896 objects) that were not used for training or calibration:

| Measure | RF-DETR Small | RF-DETR Large (default) |
|---|---|---|
| mAP@[.5:.95] | 0.299 | 0.342 |
| AP50 / AP75 | 0.392 / 0.320 | 0.445 / 0.358 |
| Mean IoU of matched boxes (score >= 0.3) | 0.884 | 0.882 |

Paired difference Large minus Small: +0.042 mAP (95% interval 0.019 to 0.064). The Large numbers come from `docker compose exec api python -m app.evaluate --project 2 --out /reports/large` with the Large weights; reports are in `reports/large/`. The conformal tables and the user study below were measured with the Small model.

Conformal labeling over 300 random calibration/test re-splits: the mean achieved error stays at or below the target (9.0% at a 10% target, 3.5% at 5%), but only a small share of objects can be auto-accepted at those levels (about 8% at 10%). The guarantee holds on average, not for every single run. The full tables and per-class results are in [`reports/conformal_project2.md`](reports/conformal_project2.md). The measured time saving comes from the user study and is reported in `reports/study_results.md`.

Open-vocabulary model (OWLv2), zero-shot, same TACO test images: mAP@[.5:.95] 0.171 (95% interval 0.153 to 0.204). The trained specialist is better by 0.128 mAP (paired 95% interval +0.098 to +0.164, significant). OWLv2 is weak on vague litter classes (other, plastic_misc, cigarette) and at its best on concrete objects such as bottles.

Classic baseline: a Faster R-CNN (torchvision `fasterrcnn_resnet50_fpn_v2`, COCO-pretrained, fine-tuned for 30 epochs on the same TACO split with `notebooks/train_fasterrcnn_taco.ipynb`, Kaggle, one T4 GPU) reaches mAP@[.5:.95] 0.177 and AP50 0.239 on the same 300 test images, below RF-DETR Small (0.299) and Large (0.342). It is only a comparison baseline and is not part of the app.

Second domain, Open Images V7 (6 classes the specialist does not know; 80 test images, 93 objects, images chosen to contain the classes): OWLv2 zero-shot reaches mAP@[.5:.95] 0.776, AP50 0.938 and finds the right class for 96.8% of the objects. Conformal labeling at a 10% target gives 9.8% mean error over 300 re-splits with 78.5% of objects auto-accepted. This is a small test set; training-data overlap between OWLv2 and Open Images was not checked. Images are CC BY 2.0, annotations CC BY 4.0; attribution per image is in `data/oi/attribution.csv`. Reports: `reports/conformal_project13_openvocab.md`, `reports/compare_project2_specialist_vs_open-vocabulary.md`.

The COCO-style AP is my own implementation (`apps/api/app/detection_metrics.py`, unit-tested on hand-made cases). It was compared once with `pycocotools` on random data during development; that comparison is not part of the test suite.

## How it works

```
browser (React + TypeScript, Konva)
   |  /api
nginx ---- FastAPI backend ---- PostgreSQL (projects, images, annotations, event log)
              |
              +---- model service (CPU) : POST /predict?model=...&labels=...
                       |-- OWLv2, open-vocabulary (labels = text prompts)
                       +-- RF-DETR Large, trained specialist (Small as a lighter alternative)
```

- **Backend** (`apps/api`): FastAPI, SQLAlchemy 2, Alembic migrations. Every annotation change is appended to an event log; the effort meter, the audit and the user study read it.
- **Model service** (`apps/model`): wraps the detectors behind a small HTTP API, so models can be swapped without touching the backend. The API chooses the model per request (`apps/api/app/model_choice.py`) and caches predictions per image, model and label set.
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
| `docs/` | Guide from labels to a trained model, limits and future work |
| `PLAN.md` | Project plan |

## Development

```bash
make api-test     # backend tests
make web-build    # frontend build
make lint         # ruff
make up           # docker compose up --build
```

Tests also run in GitHub Actions on every push: ruff, API tests, web tests, web build and the Docker build.

The original plan had more features than were built; [`docs/plan-vs-delivered.md`](docs/plan-vs-delivered.md) lists each one and what happened to it.

## Limitations

- The specialist is trained on a small dataset (TACO has 1,500 images); `other` and `cigarette` are weak classes, and it only knows litter.
- The open-vocabulary model needs no training but is slower (about 7 s per image on a CPU) and weaker on vague or abstract label names; its quality depends on how well the label name describes the object.
- Only bounding boxes are used in the editor and in the evaluation.
- Conformal guarantees assume the calibration images look like the images you label. If your images differ from the calibration set, the real error can be higher; use the audit.
- The user study had four participants (ten images per condition each; the first two used the earlier Small model, the last two the Large model). Assisted annotation was slower than manual annotation for all four (51.5 versus 24.1 seconds per image, pooled) but found more of the reference objects (recall 41.5% versus 27.1%); one participant labelled very quickly and carelessly in the manual round. This is a description, not a significance test. See `reports/study_results.md`.

## License

Apache-2.0. See [`LICENSE`](LICENSE). Third-party components and their licenses are in [`THIRD_PARTY.md`](THIRD_PARTY.md).
