# AnnoPilot (working title): Master Plan

AI-assisted image annotation platform. Open-source, model-agnostic, CPU-friendly, one-command deploy, with a reproducible benchmark that measures how much annotation effort the AI actually saves.

- **Author:** Vinay
- **Course submission:** Dec 1, 2026 (Moodle report, Git repo, demo video, exported dataset)
- **Plan written:** Nov 10, 2026
- **Scope:** full scope, nothing dropped. Work is *ordered* so the graded minimums are always protected (see section 12).

> Items marked **[VERIFY]** are claims I could not confirm from inside this planning session (licenses, exact citations, version numbers). Check each against the primary source before it goes into the repo or the report.

---

## 0. Decisions still needed from you (blockers for Day 1)

| # | Decision | Recommendation |
|---|---|---|
| 1 | Project name (repo, package, docs) | Pick a short, searchable name; check GitHub, PyPI and npm for clashes |
| 2 | Code license | Apache-2.0 (patent grant, contributor-friendly). MIT is the alternative |
| 3 | Dataset for the final export and the evaluation | See section 6.4 (criteria and candidates) |
| 4 | Study participants | Recruit 3 to 5 people by Nov 15 (classmates, friends) |
| 5 | GPU access | Kaggle (30 h/week GPU) plus Colab as backup; confirm your accounts are verified |

---

## 1. Honest effort and feasibility

My itemized estimate for the full scope is **about 345 hours** (section 11). That is higher than the ~290 h I quoted earlier in chat; the first number undercounted testing, report writing and dataset packaging.

- 345 h over the 20 days Nov 11-30 is ~17 h/day if one person did everything by hand. That is not sustainable.
- The plan therefore assumes heavy parallelization: Claude generates most code and tests, and you do the parts only you can do (training runs, running the study, timed annotation, docker verification on your machine, demo, report review). I estimate your hands-on time at **~140 h (~7 h/day)**, and the rest is generation and review.
- Because of that risk, work is **gated** (section 12). Every feature is in the plan; the order guarantees that on any day after Gate G2 you already have a submittable project.

---

## 2. Problem and target users

**Problem.** Building a detection or segmentation dataset by hand is slow: a polygon takes 30-90 s, a box 5-10 s, and quality checking is rarely done. Existing tools either lack strong built-in AI assistance, are heavy to deploy, or don't measure whether the assistance helps.

**Target users**

| Persona | Need | What they get |
|---|---|---|
| Student / researcher (primary) | Small custom dataset, little time, no GPU | CPU-only docker compose, zero-shot text prompts, click-to-mask |
| ML engineer at a small team | Iterate: label, train, relabel | Closed training loop, active-learning queue, quality checks |
| Annotation lead | Consistent labels across annotators | Roles, review workflow, inter-annotator agreement, error detection |
| Open-source contributor | Add a new model | Plugin interface plus docs |

**User stories (abridged)**
1. As a student I upload 200 images, type "helmet, person", and get draft boxes without training anything.
2. I click an object once and get a mask; I refine with positive and negative clicks.
3. I see the images the model is least sure about first.
4. I export COCO and YOLO and train immediately.
5. As a lead I see which labels look wrong and how much two annotators agree.
6. As a researcher I run one command and reproduce the effort-saved numbers.

---

## 3. Feature catalogue

Priority: **P0** = graded minimum, **P1** = professional layer, **P2** = advanced. All are in scope.

| ID | Feature | Pri | Problem solved | Acceptance criteria |
|---|---|---|---|---|
| F1 | Projects, label classes (name, colour, hotkey) | P0 | Organizing work | CRUD via UI and API; classes editable after labeling |
| F2 | Upload (multi-file, zip, folder drag-drop), thumbnails, validation | P0 | Getting data in | 500 images upload without freezing; invalid files rejected with clear errors; EXIF orientation honored |
| F3 | Canvas editor: boxes, polygons, brush/eraser mask editing, zoom/pan, undo/redo, hotkeys | P0 | Manual labeling and correcting AI | All tools have undo/redo; 60 fps pan/zoom on a 4K image |
| F4 | Detector pre-labels (accept / reject / edit, confidence slider) | P0 | Drawing every box by hand | One click labels an image; threshold slider live-filters |
| F5 | Click-to-mask (positive/negative clicks) and box-to-mask | P0 | Polygon tracing | Mask appears <1 s after a click on CPU; mask converts to editable polygon |
| F6 | Auto-save and annotation versioning | P0 | Lost work | Every change persisted; history per image |
| F7 | Export: COCO (boxes + polygons + RLE), YOLO, Pascal VOC, mask PNG | P0 | Usability of output | Exports validate with pycocotools and Ultralytics-style loaders |
| F8 | Import of the same formats | P1 | Continuing existing work | Round-trip test: export, import, export is byte-equivalent in content |
| F9 | Telemetry log of every user action | P0 | Evidence of effort saved | Events: tool use, clicks, accept/edit/delete/add, time per image |
| F10 | `bench` CLI: simulated annotator plus reports | P0 | Reproducible evaluation | One command produces all tables and plots in the report |
| F11 | Model backend plugin interface and model registry | P1 | Extensibility | A new model added in <100 lines without touching core |
| F12 | Open-vocabulary prompts (text to boxes) and Grounded-SAM (text to masks) | P1 | Cold start with no trained model | "car, person" yields boxes and masks on unseen images |
| F13 | Review workflow (unlabeled, annotated, in review, approved) | P1 | Quality control | State changes logged; filters and bulk approve |
| F14 | Label error detection | P1 | Wrong/missing labels | Precision/recall measured on synthetic noise (section 7.5) |
| F15 | Active-learning queue (uncertainty ordering) | P2 | Labeling the most useful images first | Beats random order in the learning-curve experiment |
| F16 | Closed training loop: GPU worker, fine-tune on corrected labels, model registry, auto-benchmark | P2 | Labeling gets cheaper over time | Click "Train", new model appears in the registry with metrics |
| F17 | Multi-user: auth, roles, WebSocket presence and sync, image locking | P2 | Teams | Two users on one project see each other's changes within 1 s |
| F18 | Inter-annotator agreement (box/mask IoU matching, Cohen's kappa for classes) | P2 | Measuring consistency | Report per class and per annotator pair |
| F19 | SAM 2 propagation across image sequences/video frames | P2 | Sequences | Label frame 1, propagate to N frames, correct drift |
| F20 | Hugging Face Hub integration (pull models, push datasets) | P2 | Sharing | Dataset push creates a loadable dataset card |
| F21 | Python SDK and REST API docs | P2 | Automation | `pip install` client; example notebook |
| F22 | Client-side SAM decoder (onnxruntime-web) | P1 | Latency independent of server | Per-click latency measured server vs. client |
| F23 | Async job queue (Redis plus worker), Postgres, health and metrics endpoints | P1 | Production readiness | Long jobs don't block API; `/healthz`, `/metrics` |
| F24 | Docs site, CONTRIBUTING, CODE_OF_CONDUCT, templates, CI, tagged release | P1 | Open-source quality | See section 9 |

---

## 4. System architecture

### 4.1 Overview

```
 Browser (React + TS + Konva)
   |  REST (OpenAPI) + WebSocket
   v
 API service (FastAPI) --------------------+
   |  SQLAlchemy 2 / Alembic              |
   |  Storage abstraction (disk | S3)     |
   v                                      v
 PostgreSQL                          Redis (queue, pub/sub)
                                          |
        +---------------------------------+----------------+
        v                                 v                |
 Inference worker (ONNX Runtime, CPU)   Training worker (PyTorch, GPU profile)
   - detector adapter                     - fine-tune on corrected labels
   - SAM / SAM 2 encoder + cache          - exports ONNX, registers model
   - open-vocab adapter                   - runs auto-benchmark
```

`docker compose up` starts: `web`, `api`, `worker-inference`, `postgres`, `redis`. Optional profiles: `--profile gpu` (training worker), `--profile s3` (MinIO). A `--profile minimal` uses SQLite and in-process jobs for a one-container demo.

### 4.2 Tech stack and justification

| Layer | Choice | Why |
|---|---|---|
| Frontend | React, TypeScript, Vite, Konva (canvas), Zustand, TanStack Query | Typed, fast canvas interaction, simple state |
| API | FastAPI, Pydantic v2 | Auto OpenAPI schema, async, WebSockets |
| Typed contract | OpenAPI to generated TS client | No drift between frontend and backend |
| DB | PostgreSQL (SQLite in minimal profile), SQLAlchemy 2, Alembic | Migrations, concurrent users |
| Queue | Redis with RQ or arq | Simple async jobs |
| Inference | ONNX Runtime (CPU), onnxruntime-web in the browser | One runtime for server and client; no GPU needed |
| Training | PyTorch worker | Standard for fine-tuning |
| Tests | pytest, Playwright, Hypothesis (round-trip properties) | Backend, end-to-end, format robustness |
| CI | GitHub Actions | Lint, type-check, tests, docker build |
| Docs | MkDocs Material | Quick, familiar to OSS users |

**Rule check.** Do not read, copy, or vendor code from CVAT, Label Studio, or similar annotation tools. Model libraries (SAM, detectors) and generic libraries (FastAPI, Konva) are fine when cited.

### 4.3 Data model (core tables)

- `user(id, email, password_hash, role)`
- `project(id, name, owner_id, settings_json)`
- `label_class(id, project_id, name, color, hotkey)`
- `image(id, project_id, path, width, height, sha256, status, split)`
- `annotation(id, image_id, class_id, type[box|polygon|mask], geometry_json, source[manual|model|sam|propagated], model_id, confidence, created_by, version, deleted)`
- `annotation_history(id, annotation_id, diff_json, user_id, ts)`
- `model(id, name, kind[detector|segmenter|openvocab], format, path, license, metrics_json, parent_model_id)`
- `job(id, project_id, type, status, params_json, result_json, ts)`
- `event(id, user_id, image_id, session_id, type, payload_json, ts)`  (telemetry, feeds bench)
- `review(id, image_id, state, reviewer_id, ts)`
- `embedding_cache(image_id, model_id, path)`

### 4.4 Model backend interface (the plugin contract)

```python
class ModelBackend(Protocol):
    name: str
    kind: Literal["detector", "segmenter", "openvocab"]
    license: str

    def load(self, device: str = "cpu") -> None: ...
    # detector / openvocab
    def predict_boxes(self, image: np.ndarray, prompts: list[str] | None = None,
                      conf: float = 0.25) -> list[BoxPrediction]: ...
    # segmenter
    def embed(self, image: np.ndarray) -> Embedding: ...
    def predict_mask(self, embedding: Embedding, points: list[Point],
                     box: Box | None = None) -> MaskPrediction: ...
```

Backends register through Python entry points (`annopilot.backends`). The docs include a "write your own backend" tutorial.

### 4.5 Key flows

1. **Pre-label:** UI calls `POST /images/{id}/predict` with model id and prompts; the job runs on the inference worker; boxes return as `source=model` annotations in a "proposed" state; the user accepts, edits or rejects; each action is logged as an event.
2. **Click-to-mask:** first open of an image computes and caches the encoder embedding (background job, prefetched for the next 3 images); each click runs only the decoder (server, or in the browser with F22); the mask is converted to a simplified polygon (Douglas-Peucker) and stays editable.
3. **Closed loop (F16):** approved annotations form a training set; the training worker fine-tunes the detector, exports ONNX, registers it with metrics on a held-out split, and the project switches the default pre-labeler if the new model wins.
4. **Propagation (F19):** SAM 2 video predictor tracks an object from a labeled frame; frames get `source=propagated` annotations flagged for review.

---

## 5. Repository layout

```
annopilot/
├── apps/
│   ├── web/                 # React app
│   └── api/                 # FastAPI app
├── packages/
│   ├── backends/            # model adapters (detector, sam, sam2, openvocab)
│   ├── formats/             # coco, yolo, voc, mask-png readers/writers
│   ├── quality/             # label error detection, agreement metrics
│   ├── bench/               # simulated annotator, metrics, report generation
│   └── sdk/                 # Python client
├── training/                # fine-tuning scripts + Kaggle/Colab notebooks
├── eval/                    # scripts that regenerate every number in the report
├── docs/                    # MkDocs site
├── examples/                # sample project + notebooks
├── docker/                  # Dockerfiles, compose profiles
├── .github/                 # workflows, issue/PR templates
├── LICENSE, README.md, CONTRIBUTING.md, CODE_OF_CONDUCT.md, SECURITY.md, CHANGELOG.md
└── Makefile                 # make up, make test, make bench, make docs
```

---

## 6. Models, datasets and fine-tuning

### 6.1 Model choices

| Role | Candidate | Why this one | License (checked Nov 11) |
|---|---|---|---|
| Detector (pre-labels, fine-tuned) | Bake-off between D-FINE (N/S) and RF-DETR (Nano/Small); YOLOX as fallback | Permissive licenses suitable for an Apache-2.0 repo; strong accuracy at small size; ONNX export. RF-DETR also has instance-segmentation variants worth testing | D-FINE: Apache-2.0 (code and weights). RF-DETR: Apache-2.0 for code and COCO-pretrained weights; re-check the exact size variant you pick. |
| Interactive segmentation (CPU) | MobileSAM (fast); SAM 2 tiny/small as the quality option | SAM family is the standard for click prompts; MobileSAM's encoder is small enough for CPU | MobileSAM: Apache-2.0 on the official GitHub repo (some Hugging Face mirrors are tagged MIT; cite GitHub). SAM 2: Apache-2.0 code and weights. |
| Propagation | SAM 2 | Built-in video memory for tracking masks | Apache-2.0 (checked); SA-V dataset is CC BY 4.0 |
| Open-vocabulary | OWLv2 (Grounding DINO optional) | Text-to-box without training; removes the cold-start problem | OWLv2: Apache-2.0 (Hugging Face model cards). Grounding DINO: NOT yet verified. |
| Label error detection | No separate model: uses detector/SAM outputs plus Confident-Learning-style scoring | Cheap, model-agnostic | n/a |

**Do not use Ultralytics YOLO as a runtime dependency in the repo**: it is AGPL-3.0, which would constrain your license. You may still use it as a *comparison baseline in the evaluation scripts*, kept out of the main package and cited.

**Bake-off (1 day, Nov 12-13):** run 2-3 candidate detectors zero-shot and fine-tuned for a few epochs on your dataset, pick by mAP, CPU latency (ms/image at 640 px) and license. Record the table in the report.

### 6.2 Fine-tuning plan (Kaggle/Colab)

1. Convert the dataset split to the format the chosen trainer needs (script in `training/`).
2. Notebook: install, download weights, train with fixed seeds, log metrics, save best checkpoint.
3. Export to ONNX, check parity (PyTorch vs ONNX outputs within tolerance), quantize to INT8 if CPU latency needs it and report the accuracy change.
4. Store: weights file, `model.json` (license, training data, metrics), and the notebook link in the repo.
5. Reproducibility: pinned versions, seeds, and a `training/README.md` that regenerates the numbers.

### 6.3 Splits

Train / val / test = 70 / 15 / 15 stratified by class. The **test split is never used for training or model selection**. The tool's *annotation study* uses images from the test split that the model has not seen.

### 6.4 Dataset selection criteria and candidates

Criteria: has ground-truth boxes **and** masks; redistributable license (you must submit the images); 500-3000 images; a visible domain gap vs. COCO so fine-tuning matters; clear citation.

**Recommendation (Nov 11): an Open Images V7 subset** of 5-8 mask-annotated classes that COCO does not contain, so a COCO-pretrained detector is weak zero-shot and fine-tuning shows a real gain. Annotations are CC BY 4.0 and images are CC BY 2.0 (per-image attribution required; Google gives no warranty per image, so keep a CSV of author and license per image and re-check). Use the manually drawn validation/test masks as ground truth; the training masks came from a human-corrected interactive process. Backup: Oxford-IIIT Pet (CC BY-SA 4.0, has head boxes and trimaps but not instance masks, and ShareAlike applies to the exported data). Not recommended: Global Wheat Head (boxes only). Still to check: Kvasir-SEG terms.

Decision needed by **Nov 11**.

---

## 7. Evaluation design (all numbers reproducible by `make bench`)

### 7.1 Model quality
- **Detector:** mAP@0.5 and mAP@[.5:.95] (pycocotools), per-class AP, precision-recall curves; zero-shot vs. fine-tuned vs. open-vocab; latency (ms/image, CPU, stated hardware).
- **Segmenter:** mean IoU against ground-truth masks for box prompts and for single-click prompts; **NoC@85 and NoC@90** (clicks needed to reach 85% / 90% IoU, capped at 20) with clicks simulated from the error region; Boundary-IoU optional.
- **Open-vocab:** AP on the dataset's classes with class names as prompts.

### 7.2 Simulated annotator (objective, repeatable)
For every test image, a script plays the user against ground truth:
- **Manual baseline:** cost model from published or measured per-action times (box: 2 clicks + class; polygon: N clicks + class). Calibrate the times with your own timed manual sessions (7.3) and state the assumptions.
- **Assisted:** accept all proposals above threshold; for each wrong proposal apply the cheapest fix (adjust box, delete, or add); for masks use SAM clicks until IoU >= 0.85.
- **Outputs:** actions per image, estimated seconds per image, % boxes accepted unchanged, % edited, % deleted, % added; sweep over confidence thresholds to pick the best operating point.

### 7.3 Real user study (the credibility layer)
- **Design:** within-subject, counterbalanced. Each participant annotates matched image sets A and B; half do A manual and B assisted, half the reverse. Same tool, assistance switched on/off, so interface differences don't confound.
- **N:** 3-5 participants (you included, but report you separately because you know the tool), 25 images per condition.
- **Measures:** time per image (from telemetry), actions per image, final annotation quality vs. ground truth (box IoU, mask IoU, class accuracy), and a short SUS-style questionnaire.
- **Analysis:** paired differences with 95% confidence intervals (bootstrap), Wilcoxon signed-rank test given the tiny N; report effect size, not just p-values. State clearly that N is small.
- **Ethics/logistics:** no personal data; consent line in the instructions; participants may stop anytime; telemetry is anonymized.

### 7.4 Active learning and the closed loop
- Learning curve: label images in batches of 20 via (a) random order and (b) uncertainty order; after each batch fine-tune and measure mAP on the test split. Plot mAP vs. labeled images, 3 seeds, mean and standard deviation.
- Pre-label acceptance rate vs. round number (shows labeling getting cheaper).

### 7.5 Label error detection
- **Synthetic noise protocol:** take the clean ground truth, inject known errors (flip 5% of classes, delete 5% of boxes, jitter 5% of boxes by >0.2 IoU loss, add 5% spurious boxes).
- Score each annotation by disagreement between model and label; rank; report precision@k / recall@k and PR curves per error type. Also run it on the real dataset and manually inspect the top 30 flags.
- Baseline for comparison: random ranking.

### 7.6 Inter-annotator agreement
Match boxes/masks between annotators with Hungarian matching at IoU 0.5; report F1 of agreement, class kappa, and mean IoU of matched pairs. Use the study data.

### 7.7 Latency and scale
Per-click latency (server vs. client decoder), embedding time, throughput with 1/4/8 concurrent users (simple load test), memory use. State the hardware.

### 7.8 Failure-case analysis (required by the brief)
Collect the 20 worst cases from each model; categorize (small objects, occlusion, low contrast, thin structures, crowded scenes, domain shift, ambiguous class boundaries); show 6-8 representative images with an explanation of each and a link to the cause in the model design. Add a table of failure categories with counts.

---

## 8. UX plan (details that make it feel professional)

- Keyboard-first: number keys select class, `B` box, `P` polygon, `S` SAM, `Enter` accept, `Del` delete, `Ctrl+Z/Y`, arrow keys next/previous image, `Tab` cycle objects.
- Proposed (AI) annotations drawn dashed and a different tint; accepted ones solid. Confidence shown on hover.
- Left rail: image list with status badges and filters; right rail: object list with class, source, confidence; bottom: progress bar and session timer.
- SAM mode: left click positive, right click negative, `Esc` cancels, `Enter` commits to the object list.
- Safe defaults: confirm destructive bulk actions, undo stack survives navigation within a session.
- Accessibility: colour-blind-safe class palette, visible focus states, contrast checks.

---

## 9. Engineering and open-source standards

- **Quality gates:** ruff, mypy (backend), ESLint and tsc (frontend), pre-commit, coverage reporting (target >= 80% on `packages/`).
- **Tests:** unit tests for formats (with Hypothesis round-trips), backend adapters with tiny fixtures, API tests, Playwright end-to-end flow (upload, pre-label, correct, export), a performance smoke test.
- **CI (GitHub Actions):** on PR: lint, type-check, tests, docker build; on tag: build and publish images and the SDK.
- **Docker:** multi-stage builds, non-root user, pinned base images, healthchecks, model weights downloaded on first run or pulled from a release asset (not committed to git).
- **Security basics:** upload size and type limits, image-decompression-bomb guard, path traversal protection, password hashing, rate limiting on auth, secrets via env, `SECURITY.md`.
- **Docs (MkDocs):** quick start, concepts, user guide with screenshots, architecture, "write a model backend", benchmark guide, API reference, FAQ.
- **Governance files:** LICENSE, CONTRIBUTING (setup, commit style, PR checklist), CODE_OF_CONDUCT, issue and PR templates, `good first issue` labels, ROADMAP.md, CHANGELOG (Keep a Changelog), semantic versioning, tagged **v0.1.0** release.
- **Attribution:** a `THIRD_PARTY.md` listing every model, library and dataset with license and citation.

---

## 10. Day-by-day schedule

Hours are *total effort* including Claude-generated work; "You" marks your personal hands-on tasks. Gates are in bold.

| Date | Focus | Work packages | Your hands-on tasks |
|---|---|---|---|
| Tue Nov 10 (tonight) | Decisions | Answer section 0 | Choose name, license; shortlist datasets |
| Wed Nov 11 | Foundation | WP0 repo/CI/docker skeleton; dataset chosen; backend skeleton | Create GitHub repo; start Kaggle account check; recruit study participants |
| Thu Nov 12 | Detector bake-off + backend core | WP5 start (baseline training runs); WP1 (projects, images, upload) | Run Kaggle notebooks |
| Fri Nov 13 | Editor core | WP2: canvas, boxes, polygons; WP1 annotation CRUD | Review UI; pick detector from bake-off |
| Sat Nov 14 | Editor + formats | WP2 undo/redo, hotkeys; WP3 COCO export | Launch final detector fine-tune |
| Sun Nov 15 | Model interface | WP4 backend interface + detector adapter; WP9 design | Confirm study participants |
| Mon Nov 16 | **Gate G1**: end-to-end skeleton (upload, draw, export COCO, detector pre-labels) | Fix and integrate | Run the stack with `docker compose up` on your machine |
| Tue Nov 17 | SAM | WP6 server encoder + decoder + cache | Download/verify SAM weights licenses |
| Wed Nov 18 | SAM + telemetry | WP6 UI (clicks, polygon conversion); WP14 events | Test click-to-mask on real images |
| Thu Nov 19 | Bench CLI | WP14 simulated annotator; detector ONNX integrated | Fine-tune results review |
| Fri Nov 20 | Open-vocab + review workflow | WP7; F13 | Spot-check Grounded-SAM outputs |
| Sat Nov 21 | Quality + queue | WP9 label error detection; WP13 Postgres/Redis/jobs | Prepare study images and instructions |
| Sun Nov 22 | **Gate G2**: all P0 complete, tool stable for the study | WP16 test pass; bug fixing | Pilot study with 1 person |
| Mon Nov 23 | Study + active learning | WP15 run study (participants); WP8 queue | Run study sessions |
| Tue Nov 24 | Study + training loop | WP15 continues; WP8 training worker | Run study sessions; GPU worker test on Kaggle |
| Wed Nov 25 | Collaboration | WP10 auth, roles, WebSocket sync, IAA | Two-person test |
| Thu Nov 26 | Propagation + Hub | WP11 SAM 2; WP12 HF Hub and SDK | Test sequences |
| Fri Nov 27 | **Gate G3**: feature freeze | Run all experiments (`make bench`); WP17 docs site | Annotate final dataset (timed); verify numbers |
| Sat Nov 28 | Final dataset + report | WP20 export package; WP19 report sections 1-6 | Review report draft |
| Sun Nov 29 | Report + demo | WP19 sections 7-9; WP18 demo script | Record demo video |
| Mon Nov 30 | **Gate G4**: release | Tag v0.1.0; final README check; fresh-machine docker test | Upload to Moodle; submit repo and dataset links |
| Tue Dec 1 | Buffer | Fix anything found in the fresh-machine test | Submit before the deadline |

**Daily rhythm:** stand-up note at start (what ships today), commit often, end-of-day `main` must always run via `docker compose up`.

---

## 11. Hours budget

| WP | Work package | Hours |
|---|---|---|
| WP0 | Repo, CI, tooling, docker skeleton | 8 |
| WP1 | Backend core (API, DB, migrations, storage, auth stubs) | 24 |
| WP2 | Frontend editor (canvas, tools, undo/redo, review queue UI) | 32 |
| WP3 | Formats import/export plus round-trip tests | 12 |
| WP4 | Model backend interface, registry, detector adapter | 12 |
| WP5 | Detector bake-off, fine-tune, ONNX export, eval | 14 |
| WP6 | SAM interactive (server encoder/decoder, cache, client-side decoder) | 22 |
| WP7 | Open-vocabulary and Grounded-SAM pipeline | 14 |
| WP8 | Active-learning queue and closed training loop | 28 |
| WP9 | Label error detection | 15 |
| WP10 | Multi-user: auth, roles, sync, agreement metrics | 25 |
| WP11 | SAM 2 propagation | 20 |
| WP12 | Hugging Face Hub and Python SDK | 15 |
| WP13 | Async queue, Postgres, observability | 10 |
| WP14 | Telemetry and `bench` CLI | 14 |
| WP15 | User study (design, run, statistics) | 15 |
| WP16 | Testing (pytest, Playwright, load) | 16 |
| WP17 | Docs site, contributor files, release | 12 |
| WP18 | Demo video | 5 |
| WP19 | Report | 24 |
| WP20 | Final dataset annotation and export package | 8 |
| | **Total** | **345** |

---

## 12. Risk register and protection rules

### 12.1 Priority ladder (build order = protection order)
1. **P0 first** (WP0-6, 14, 19, 20, 18): this alone satisfies every graded line of the brief.
2. **P1 next** (WP7, 9, 13, 15, 16, 17 plus F8, F11, F13, F22).
3. **P2 last** (WP8, 10, 11, 12): built on top of a working P0/P1 system.

Rule: **never start a P2 item while a P0 item is failing.** If the schedule slips at a gate, the item furthest down the ladder moves to the post-submission roadmap and the report describes it honestly as "implemented / partially implemented / planned". Nothing is faked.

### 12.2 Risks

| Risk | Likelihood | Impact | Mitigation |
|---|---|---|---|
| Schedule overrun (345 h in 20 days) | High | High | Gates G1-G4; ladder above; parallel generation; strict daily "main always runs" rule |
| SAM too slow on CPU | Medium | High | MobileSAM; resize to <=1024 px; embedding cache plus prefetch; client-side decoder |
| Detector fine-tune underperforms | Medium | Medium | Bake-off early; try a larger backbone on Kaggle GPU; report honestly with analysis |
| Model license conflict | Medium | High | Verify licenses on Day 1; keep AGPL models out of the main package |
| Dataset license blocks redistribution | Medium | High | Decide dataset by Nov 11; keep a backup candidate |
| Study participants unavailable | Medium | Medium | Recruit now; minimum viable study is 3 people; supplement with the simulated annotator |
| Kaggle/Colab quota or session limits | Medium | Medium | Checkpoint every epoch; use both platforms; train a smaller model if needed |
| Docker image too large or weights missing | Medium | Medium | Download weights at first run; fresh-machine test on Nov 30 |
| WebSocket sync bugs | Medium | Low | Keep last-write-wins with image locking; document limits |
| Burnout / other coursework | High | High | Fixed daily stop time; the ladder allows dropping P2 without failing the project |

---

## 13. Submission deliverables, mapped

| Deliverable | Where it comes from | Done when |
|---|---|---|
| Report (Moodle) | Section 14 outline; numbers from `make bench` | PDF built from the same figures as the repo |
| Source code (link) | GitHub repo, tagged v0.1.0 | `docker compose up` works on a clean machine; README complete; `eval/` reproduces results |
| Demo video (Moodle) | Script in section 15 | 5-8 min, shows upload, model-assisted annotation, correction, export |
| Exported annotation (link) | WP20 | One dataset annotated with the tool, exported as COCO (plus YOLO) with images, licenses and citation included, hosted with a stable link |

Requirement check against the brief: annotate images (F2-F3), AI assistance integrated in the app (F4-F5, F12), usable output (F7), evidence (section 7), choices justified (section 14), pretrained models cited, no forked annotation tools (section 4.2 rule).

---

## 14. Report outline (for Moodle)

1. **Introduction:** problem, target users, contributions (short).
2. **Related work and positioning:** existing tools described at a feature level; what is different here. (Cite published papers and official docs, not code you read.)
3. **Features and rationale:** one subsection per feature group: problem, design, why this approach.
4. **System architecture:** diagram, data model, how models are integrated, plugin interface, deployment.
5. **Models and fine-tuning:** bake-off table, chosen models, training setup, ONNX export, licenses.
6. **Datasets:** sources, licenses, splits, the exported dataset.
7. **Evaluation:** 7.1-7.7 with tables and plots; confidence intervals; hardware stated.
8. **Failure cases:** gallery and categorization.
9. **Limitations and future work:** small user study, domain coverage, CPU speed limits, what is partially implemented.
10. **Reproducibility:** exact commands, versions, seeds.
11. **References:** every model, library and dataset (section 17).

---

## 15. Demo video script (5-8 minutes)

1. 0:00 Title, one-sentence pitch, `docker compose up` in the terminal.
2. 0:30 Create a project, add classes, upload images.
3. 1:30 Text prompt pre-labeling, confidence slider, accept/reject.
4. 2:45 Click-to-mask with positive and negative clicks; box-to-mask.
5. 4:00 Correct errors manually; show the label error detection panel.
6. 4:45 Active-learning queue; start a training run; new model in the registry.
7. 5:30 Two users on one project; review workflow; agreement view.
8. 6:15 SAM 2 propagation on a short sequence.
9. 6:45 Export COCO and show it loading in a script; show the `bench` results.
10. 7:30 Closing: roadmap and how to contribute.

Record in 1080p with a clean browser profile; add captions; rehearse once.

---

## 16. Open-source launch checklist

- [ ] LICENSE and `THIRD_PARTY.md` complete
- [ ] README with a GIF, quick start, feature list, benchmark highlights
- [ ] CI badge green on `main`
- [ ] Fresh-machine install test (Linux and macOS) of the one-command setup
- [ ] Docs site published (GitHub Pages)
- [ ] v0.1.0 release with notes, Docker images, sample project
- [ ] 8-10 well-scoped `good first issue` tickets and a public ROADMAP.md
- [ ] Short announcement post (blog or LinkedIn) with a demo GIF; share in relevant communities **after** your course submission

---

## 17. References to cite **[VERIFY exact titles, venues, versions, and license text]**

Models
- Kirillov et al., *Segment Anything*, 2023.
- Ravi et al., *SAM 2: Segment Anything in Images and Videos*, 2024.
- Zhang et al., *Faster Segment Anything: Towards Lightweight SAM for Mobile Applications* (MobileSAM), 2023.
- Minderer et al., *Scaling Open-Vocabulary Object Detection* (OWLv2), 2023.
- Liu et al., *Grounding DINO*, 2023; Ren et al., *Grounded SAM*, 2024.
- Ge et al., *YOLOX*, 2021.
- Peng et al., *D-FINE*, 2024; Zhao et al., *DETRs Beat YOLOs on Real-time Object Detection* (RT-DETR), 2023.

Methods and metrics
- Lin et al., *Microsoft COCO: Common Objects in Context*, 2014 (also the COCO format and mAP protocol).
- Northcutt et al., *Confident Learning: Estimating Uncertainty in Dataset Labels*, 2021.
- Sofiiuk et al. (and related interactive segmentation papers) for the NoC@IoU protocol.
- Brooke, *SUS: A quick and dirty usability scale*, 1996 (if the questionnaire is used).

Libraries (cite name, version, license): FastAPI, Pydantic, SQLAlchemy, Alembic, React, Konva, ONNX Runtime, PyTorch, pycocotools, OpenCV, Hugging Face Transformers / Hub, Redis, PostgreSQL, Playwright, MkDocs Material.

Datasets: the chosen dataset's official paper and license page, plus any dataset used for the bake-off or the learning-curve experiment.

---

## 18. Immediate next actions (next 24 hours)

1. Answer section 0 (name, license, dataset shortlist).
2. Create the GitHub repo and add the LICENSE.
3. Verify Kaggle GPU quota and Colab access.
4. Message 3-5 potential study participants.
5. Tell me "go", and I start WP0 and WP1 (repo skeleton, CI, docker compose, backend) in the next session.

---

## 19. Grade 1.0 strategy

**Honest framing.** A grade depends on the lecturer's rubric, which I have not seen, and nobody can guarantee a 1.0. This section aims the work at what a 1.0 usually requires: every item in the brief done *excellently*, with evidence. Extra features help only if the core items are flawless. A half-finished advanced feature can *lower* the grade, so it ships only if it passes the rule in 19.3.

### 19.1 Ask the lecturer / check Moodle (do this by Nov 11)
1. Is there a grading rubric or weighting? Which parts weigh most (report, code, video, dataset)?
2. Page limit and format of the report? Required citation style?
3. Individual or group submission?
4. May peers be study participants? Any ethics requirement?
5. Any restriction on dataset choice or on using Hugging Face / Kaggle models?
6. Is the demo video length limited?
7. Is a live presentation expected?

Adjust the plan to the answers; the rubric overrides my assumptions.

### 19.2 What a 1.0 looks like, per graded item

| Brief item | 1.0-level evidence |
|---|---|
| Problem and target users | Concrete personas, a measured pain point (your own timing data: seconds per box/polygon manual), and a clear statement of what is new vs. existing tools |
| Features and why each helps | Every feature has: user problem, design decision, alternative considered, and a measured effect where possible |
| Architecture and model integration | One clear diagram; sequence diagram of the pre-label and click flows; explanation of why models run behind the plugin interface; latency numbers |
| Model choices and fine-tuning | Bake-off table (candidates, mAP, latency, license), chosen model with reasons, training setup, seeds, before/after metrics, ablations (e.g. with/without fine-tuning, FP32 vs INT8) |
| Evaluation: quality | mAP, IoU, NoC@85/90 with confidence intervals; multiple seeds; held-out test set never touched during selection |
| Evaluation: effort saved | Simulated annotator **and** a real, counterbalanced user study with paired statistics and honest N; same tool, assistance on/off |
| Failure cases | Categorized, quantified, with images and a causal explanation, plus what would fix each |
| Limitations and references | Candid limitations (small study, domain coverage, CPU speed); every model, library and dataset cited with license |
| Code | Fresh-machine `docker compose up` works first try; README with a quick start, screenshots and troubleshooting; `make bench` reproduces every number in the report |
| Demo video | Covers upload, model-assisted annotation, correction, export in a clean, rehearsed flow within the length limit; no dead time |
| Exported dataset | Standard COCO (and YOLO) export, images included, README with license/citation/stats, validated by loading in pycocotools |

### 19.3 Rules that protect the grade
1. **Every claim has a number, every number has a script.** If a figure is in the report, `eval/` regenerates it. Report, README and video must show identical numbers.
2. **Every choice shows the alternative.** Use a small decision table (options, criteria, result) for the detector, segmenter, stack, and format choices.
3. **No overclaiming.** With N of 3-5, say "preliminary" and report confidence intervals. Graders reward honest statistics over inflated claims.
4. **An advanced (P2) feature ships only if** it has tests, documentation, a demo path, and either an evaluation or an explicit "experimental" label in the report. Otherwise it moves to the roadmap and is described as such.
5. **Depth beats breadth in the report.** Put the P0/P1 material first and in full detail; the P2 features get a shorter "extended capabilities" chapter.
6. **Clean-machine proof.** Before submitting, run the whole setup on a machine or VM that has never seen the project, following only the README. Fix every snag.

### 19.4 Independent quality review (added to the schedule)
- **Nov 22 (Gate G2):** a self-audit against the rubric table in 19.2.
- **Nov 29:** a review by a separate reviewer who has not seen the work being produced. I can run this as an independent agent that reads the report, runs the repo's tests, follows the README and checks that every number in the report matches the scripts' output. You also ask one classmate who has not seen the project to follow the README cold.
- **Nov 30:** fix all findings, then tag v0.1.0.

### 19.5 Report polish checklist
- [ ] Abstract and a clear contributions list on page 1
- [ ] Figures vector-quality, readable, consistent colours, captions that stand alone
- [ ] Tables with units and the hardware used for timing
- [ ] Section cross-references and a numbered requirement-to-evidence table (brief item, section, file, script)
- [ ] Spelling and grammar pass; consistent terminology
- [ ] References complete, consistent style, licenses stated
- [ ] Appendix: reproduction commands, versions, seeds, full per-class results
- [ ] Final PDF checked on another device

### 19.6 Honest risk to the 1.0
The main threat is not missing features; it is **running out of time and submitting something rushed**. The cheapest protection is the gate system in section 12: at Gate G3 (Nov 27) all features freeze, and the last four days go to the report, the review and the clean-machine test.

---

## 20. Verified facts and defaults adopted (Nov 11)

**Verified against primary or model-card sources today**
- D-FINE: Apache-2.0 for code and pretrained weights. Caution: the authors warn that very simple category sets can overfit, and community mirrors report open fine-tuning issues. Hence the bake-off with RF-DETR; keep YOLOX as a fallback.
- RF-DETR: Apache-2.0 code and COCO-pretrained weights; segmentation variants exist.
- MobileSAM: Apache-2.0 on the official repo; some HF mirrors say MIT. Cite the GitHub repo and keep the license text.
- SAM 2: Apache-2.0 code and weights; evaluation code BSD-3; SA-V dataset CC BY 4.0.
- OWLv2: Apache-2.0 (HF model cards).
- Open Images V7: annotations CC BY 4.0, images CC BY 2.0 with per-image attribution.
- Oxford-IIIT Pet: CC BY-SA 4.0, head boxes and trimaps only.
- Still unverified: Grounding DINO, Kvasir-SEG, exact RF-DETR size-variant licenses, exact paper citations.

**Defaults adopted so work can start (change any of them and I will adjust)**
1. Code license: Apache-2.0 (compatible with the Apache/BSD dependencies above). The dataset keeps its own license, stored separately from the code.
2. Working name: AnnoPilot, trivially renameable until the first public release.
3. Dataset: Open Images V7 subset (section 6.4).

**Today's order of work**
1. Pick the dataset classes: from the OI metadata CSVs, choose classes with masks in validation/test, absent from COCO, with at least ~150 images each. (If the sandbox cannot reach the OI download host, you run one small script I provide and paste back the counts.)
2. Create the GitHub repo with the Apache-2.0 LICENSE and the skeleton from WP0.
3. Start the detector bake-off notebooks on Kaggle.
4. Message the study participants and the lecturer (section 19.1).

---

## 21. Distinctive features beyond the brief (added Nov 11)

The brief (slides: Requirements, Submission) lets us choose the feature set, and the lecturer rewards uniqueness and breadth. Principle: a feature counts as *unique* only if mainstream tools do not offer it in this form **and** we can measure its effect. Every feature below therefore has an evaluation hook, so it adds evidence to the report rather than just length.

Rule check: none of these wraps or forks an existing annotation tool; they use embedding/detection models and our own code.

### 21.1 New features

| ID | Feature | What the user gets | Why it is distinctive | Evaluation hook |
|---|---|---|---|---|
| F25 | **Label-by-example** | Select 1-5 labeled objects as exemplars; the tool finds similar objects in all other images and proposes boxes (and masks via SAM) | Turns "label one, get the rest" into a one-click workflow, no training and no text prompt needed | Precision/recall of proposals vs. ground truth as a function of exemplar count (1, 3, 5); images labeled per minute with and without |
| F26 | **Semantic search and find-similar** | Search the dataset by text ("a red car at night") or by clicking "more like this" | Makes large datasets navigable and speeds up targeted labeling of rare cases | Recall@k on class-based queries; search latency |
| F27 | **Near-duplicate detection and leakage-aware splits** | Groups near-identical images and builds train/val/test splits that never separate a group | Most tools split randomly, which silently inflates test scores | Count near-duplicate pairs crossing random vs. grouped splits; mAP inflation under random split |
| F28 | **Dataset health dashboard** | Class balance, box size and aspect distributions, crowding, empty images, blur/brightness outliers, annotator speed | One screen tells you what to fix before training | Seeded-defect test: inject known problems, measure detection rate |
| F29 | **Live effort-saved meter** | Real-time counter of estimated time and actions saved versus a manual baseline, shown in the UI and exported to CSV | The tool measures its own benefit; also supplies the report evidence | Baseline calibrated on your timed manual sessions (section 7.3); compare meter vs. measured |
| F30 | **Calibrated confidence** | The confidence slider means what it says (a 0.8 box is right about 80% of the time) | Raw detector scores are not probabilities; calibration makes accept-above-threshold decisions trustworthy | ECE before/after calibration, reliability diagram |
| F31 | **Multi-model ensemble with box fusion** | Combine detector, open-vocabulary and fine-tuned model outputs with Weighted Boxes Fusion | Better pre-labels without any new training | mAP gain of ensemble vs. best single model |
| F32 | **Model arena** | See 2-3 models' predictions side by side on one image and pick the best with one click | Lets the annotator choose per image; the choices become data on which model suits which case | Win-rate per model per class; selection time |
| F33 | **"When to stop labeling" advice** | Estimates from the learning curve when the next 20 labels add less than a chosen mAP gain | Prevents over-labeling; a rare feature in annotation tools | Predicted vs. actual mAP gain on held-out rounds |
| F34 | **Annotation query language and bulk actions** | Filter and edit by expression, e.g. `class=person AND area<500 AND conf<0.5`, then bulk delete, relabel or send to review | Power-user speed for cleanup; no click-by-click editing | Time to fix a seeded set of 50 errors: bulk vs. manual |
| F35 | **VLM second opinion (experimental)** | A small vision-language model checks flagged labels ("is this crop a helmet?") | An independent reviewer for the error-detection panel | Agreement with ground truth on injected errors vs. F14 alone; clearly labeled experimental |

### 21.2 Shared infrastructure (build once, reuse)
An **embedding service** (image and crop embeddings from a self-supervised or CLIP-style model, cached in the database) powers F25, F26, F27 and F35. Budget about 8 h for it. Candidate models **[VERIFY licenses before use]**: DINOv2, CLIP, SigLIP. The Weighted Boxes Fusion paper (Solovyev et al., 2021) and its library should be cited for F31.

### 21.3 Hours and priority

| Feature | Hours |
|---|---|
| Embedding service (shared) | 8 |
| F25 Label-by-example | 14 |
| F26 Semantic search | 10 |
| F27 Duplicates and leakage-aware splits | 10 |
| F28 Health dashboard | 8 |
| F29 Effort-saved meter | 6 |
| F30 Calibrated confidence | 5 |
| F31 Ensemble fusion | 10 |
| F32 Model arena | 10 |
| F33 Stopping advice | 6 |
| F34 Query language and bulk actions | 8 |
| F35 VLM second opinion | 10 |
| **Added total** | **105** |

The plan's total becomes about **450 hours**. That is more than a single person can deliver by Dec 1 even with heavy code generation, so the gate system in section 12 is what keeps the submission safe.

**Order by value per hour (signature set first):**
1. Signature set, ~51 h with the shared embedding service: **F29, F30, F28, F27, F25, F34**. These are cheap, strongly differentiating and each has a clean evaluation.
2. Second wave: **F26, F31, F33**.
3. Last: **F32, F35**.

The ladder from section 12 extends to these: nothing here starts before the P0 gate (G2) passes, and each feature that ships needs tests, docs, a demo path and its evaluation row (section 19.3 rule 4). Anything unfinished is described honestly in the report as roadmap.

### 21.4 Report and demo impact
- Report: a new chapter "Distinctive features" with one paragraph per shipped feature (problem, method, measured result), placed after the core evaluation.
- Demo video: add a 60-90 s segment showing label-by-example, the query language and the effort meter; they demo well and are quick to show.

## 22. Decisions log, 11 Nov 2026 (supersedes sections 6.4 and 20 where they conflict)

### 22.1 Dataset: TACO (litter in the wild) is the main dataset
- Source: official TACO annotations (1,500 images, 4,784 polygon annotations, 60 classes; mirrors state CC BY 4.0, per-image attribution kept in `attribution.csv`). Verify the license wording before redistributing the exported dataset.
- The 60 classes are merged into 9 groups (bottle, cap_lid, can_metal, cup_container, carton_paper, bag_wrapper, cigarette, plastic_misc, other) by `scripts/prepare_taco.py`.
- Seeded image-level split: train 825, val 150, calib 225, test 300 images. The calibration split is never used for training.
- MicroVision was rejected: boxes only (no masks for SAM evaluation), only 5 classes, and no license stated in the paper.
- The Open Images six-class subset (`scripts/select_oi_classes.py`) stays as an optional second domain for a stress test, only if time allows.
- Known quirk: 60 TACO images carry EXIF rotation; images must be EXIF-transposed before use or boxes are misplaced.

### 22.2 Headline contribution: controlled labeling quality plus effort routing
- The user sets a target error rate. Conformal labeling (Benjamini-Hochberg over conformal p-values, calibrated on a small human-labeled set) decides which model labels may be auto-accepted. A random audit of accepted labels checks target versus achieved error. Exports carry a quality certificate.
- Published method (conformal labeling); our contribution is adapting it to detection boxes and masks inside a working annotation tool and measuring it. State this openly in the report.
- Three-tier routing: certified auto-accept, fast confirm-or-correct for medium confidence, draw (with SAM clicks) for the rest. Most saved time is expected from tier 2; measure it in the user study.
- Limits to state in the report: guarantee holds on average, not per run (see spike); needs exchangeable calibration data; objects the detector never finds are not covered (about 30% of objects at IoU 0.5); correctness rule (class match and IoU >= 0.5) is a design choice.

### 22.3 Spike results (RF-DETR Small, 10 epochs, one T4; notebook `annopilot-spike`)
- Training: validation mAP@[.5:.95] about 0.34, mAP@0.5 about 0.41; best epoch 6 to 7, no gain from more epochs (reproduced twice: 0.3396, 0.3403).
- Predictions at confidence >= 0.1 on calib+test: about 9.5% correct; the detector finds 66% (calib) and 70% (test) of objects with the right class at IoU >= 0.5.
- Conformal control over 300 random re-splits of calib+test images (mean achieved error versus target): 3.5% vs 5%, 9.2% vs 10%, 14.5% vs 15%, 19.7% vs 20%, 30.1% vs 30%. The 90th percentile of error is above the target (for example 15.7% at a 10% target), and the single fixed calib-to-test split exceeded the target at 10% (20.1%). Report mean and spread, not one split.
- Share of objects auto-labeled (mean): 2.5% at a 5% target, 8.1% at 10%, 12.8% at 15%, 17.1% at 20%, 24.2% at 30%. A hand-picked fixed threshold of 0.7 gave a similar yield (14%) at about 20% error; conformal control adds predictability, not extra yield.
- Fixed-threshold baseline error among accepted labels on test: 59% at 0.3, 33% at 0.5, 20% at 0.7, 4% at 0.9.
- Consequences: (1) the detector must improve (RF-DETR Medium, higher resolution or the segmentation variant; run on Kaggle in the background while the app is built); (2) effort savings are demonstrated through three-tier routing, not auto-accept alone; (3) keep `data/spike/checkpoint_best_total.pth` as the first integration model for the app.

### 22.4 Compute notes
- No local NVIDIA GPU; training runs on Kaggle (2x T4, 30 GPU hours per week). Set Persistence to "Files only"; sessions otherwise wipe files. Stop the session when idle to save quota.
- Use `rfdetr[train,loggers]` (plain `rfdetr` lacks training dependencies).
