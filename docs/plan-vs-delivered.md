# Plan versus what was delivered

`PLAN.md` was written on 10 November with a catalogue of 35 features (F1 to F35). I did not build all of them. This page says, per feature, what happened. "Done" means it is in the app and covered by tests; "Different" means I solved the same problem another way; "Not done" means it is absent.

## Core features (F1 to F24)

| ID | Planned | Status | What exists |
|---|---|---|---|
| F1 | Projects, labels | Done | Per-project labels that the user defines; colours and keys 1 to 9 |
| F2 | Upload and validation | Done, smaller | Multi-file drag and drop, validation, exact duplicate detection, EXIF rotation. No zip or folder upload |
| F3 | Editor with boxes, polygons, masks, undo | Smaller | Boxes with zoom, pan, resize and shortcuts. No polygons, no brush, **no undo/redo** |
| F4 | Detector pre-labels | Done | Accept, correct or reject; score slider; three models and an Auto choice |
| F5 | Click to mask | Different | **Click to box** with SAM: one click gives a tight box. The mask is not kept |
| F6 | Auto-save and versioning | Partly | Every change is saved at once and logged in an append-only event table; there is no history view |
| F7 | Export | Done, smaller | COCO, YOLO, Pascal VOC with a quality certificate. No mask PNG, no RLE |
| F8 | Import | Not done | Images and labels from scripts only (`scripts/`) |
| F9 | Telemetry | Done | Every create, update and delete is logged and feeds the effort estimate and the user study |
| F10 | One `bench` command | Different | Separate commands for evaluation, comparison, conformal tables, audit and study (listed in the README), not one `make bench` |
| F11 | Model plug-in interface | Partly | One model service with three detectors behind one `/predict`; adding a model means a new class in `detector.py` |
| F12 | Open-vocabulary prompts | Done | OWLv2 with the project's label names. No Grounded-SAM |
| F13 | Review workflow | Partly | A review queue for medium-confidence boxes and "next to review"; no states or bulk approval |
| F14 | Label error detection | Different | The audit samples auto-accepted boxes and reports the error with a 95% interval; no per-box error ranking on synthetic noise |
| F15 | Active learning | Not done | |
| F16 | Closed training loop | Not done | The export, split script and notebook path is documented in `docs/labels-to-model.md` |
| F17 | Multi-user | Not done | |
| F18 | Inter-annotator agreement | Done, offline | Second-rater agreement and Cohen's kappa for the audit (`reports/second_rater/`) |
| F19 | Video propagation | Not done | |
| F20 | Hugging Face Hub | Partly | Both trained models and the dataset card are on the Hub, uploaded by hand; no in-app push |
| F21 | SDK and API docs | Partly | REST API with the generated OpenAPI page; no pip package |
| F22 | Client-side SAM | Not done | SAM runs in the model service |
| F23 | Job queue, health | Partly | Auto-label runs as a polled background job; `/api/healthz`. The Redis container runs but is not used, and there is no `/metrics` |
| F24 | Open-source files and CI | Partly | LICENSE, CONTRIBUTING, third-party list, GitHub Actions (lint, tests, build). No code of conduct, issue templates or tagged release |

## Distinctive features (F25 to F35)

| ID | Planned | Status | What exists |
|---|---|---|---|
| F25 | Label by example | Not done | |
| F26 | Semantic search | Not done | |
| F27 | Near-duplicate detection and leakage-aware splits | Partly | Exact duplicates by hash; the split script splits by image with a seed. No near-duplicate groups |
| F28 | Dataset health dashboard | Partly | **Dataset check**: balance, thin labels, tiny and doubled boxes, empty images. No blur or brightness outliers |
| F29 | Effort-saved meter | Done, with a caveat | Shown as a per-box estimate; in the user study assisted labelling was slower per image (51.5 s against 24.1 s), and the panel says so |
| F30 | Calibrated confidence | Different | Conformal calibration with Benjamini-Hochberg turns the score into an error-controlled accept rule; no reliability diagram |
| F31 | Ensemble box fusion | Partly | Offline experiment averaging two detectors' scores; not in the app, and the gain was not reliable at the 10% target |
| F32 | Model arena | Partly | Offline paired comparison with confidence intervals; no side-by-side view in the editor |
| F33 | When to stop labelling | Not done | |
| F34 | Query language and bulk actions | Not done | |
| F35 | VLM second opinion | Not done | |

## Added during the project, not in the plan

- Conformal auto-labelling with a target error rate, and an audit with Wilson intervals; the 10% target was **not** met in the final audit (17.4% wrong).
- A user study with four people, a second-rater check, a failure breakdown, a per-class table, a speed benchmark, and two negative or inconclusive experiments (confuser labels, two-detector average), all kept in `reports/`.
- A COCO generalist model (80 classes) in the Auto routing, so common objects work without training.
- The specialist's class names became configuration (`MODEL_CLASSES`), so no label is fixed in the source.
