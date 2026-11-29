# From your labels to a trained model

AnnoPilot labels images and exports the labels. Training a detector on them is a separate step on purpose: the training needs a GPU, which most laptops do not have. This page shows the path, using what is already in this repository.

## 1. Export

On the project page open **Export** and pick a format:

| Format | Contents | Use it with |
|---|---|---|
| COCO | `annotations.json` and `images/` | RF-DETR, Faster R-CNN (torchvision), most research code |
| YOLO | `labels/*.txt`, `data.yaml`, `images/` | Ultralytics YOLO and tools that read YOLO files |
| Pascal VOC | `Annotations/*.xml`, `images/` | older tools |

Every export includes `certificate.json`, which says how many boxes were drawn by a person, confirmed by a person, or accepted automatically, and `README.txt`. Run **Check dataset** first and fix what it finds (thin labels, tiny or doubled boxes, images without boxes).

## 2. Lay out the folders

RF-DETR expects `train/`, `valid/` and `test/` folders, each with its images and a `_annotations.coco.json`. Unzip the COCO export and run:

```bash
python scripts/export_to_rfdetr.py my_export/ rfdetr_dataset/ --seed 0
```

The script splits by image (80% train, 10% valid, 10% test, changeable with `--valid` and `--test`), so one image never appears in two splits. It copies the images, because symbolic links are unreliable on Windows. I tested the script on a small synthetic export for the folder layout; I have not yet trained a model on an export made by this exact path.

## 3. Train on a free GPU

The notebook `notebooks/train_rfdetr_taco.ipynb` is the one used for the specialist in this project (Kaggle, one T4 GPU, 10 epochs, batch size 8, RF-DETR Small). To train on your own labels, upload `rfdetr_dataset/` as a Kaggle dataset, skip the TACO preparation cells and point `dataset_dir` at your folder:

```python
from rfdetr import RFDETRSmall

model = RFDETRSmall()
model.train(dataset_dir="rfdetr_dataset", epochs=10, batch_size=8, grad_accum_steps=2,
            lr=1e-4, output_dir="rfdetr_out", device="cuda:0")
```

The best weights are written to `rfdetr_out/checkpoint_best_total.pth`. `notebooks/train_fasterrcnn_taco.ipynb` shows the same idea with torchvision's Faster R-CNN as a baseline.

## 4. Load the model into AnnoPilot

1. Copy `checkpoint_best_total.pth` to `data/spike/mine/checkpoint_best_total.pth` in the repository (`data/spike` is mounted at `/models` in the model container).
2. In `docker-compose.yml`, or in your shell before starting, set `MODEL_CHECKPOINT=/models/mine/checkpoint_best_total.pth` and `MODEL_CLASSES=` your labels, comma-separated, in the order the model was trained on (the order of `categories` in the COCO file).
3. Run `docker compose up -d --build model`. The **Trained specialist** entry in the Model list now suggests your labels. The RF-DETR size (Small, Medium or Large) is read from the checkpoint.

If the file is already at `MODEL_CHECKPOINT`, nothing is downloaded; the default download URL only applies when no file is there.

## 5. Check that it helped

Hold back the `test` split, measure the model there (`scripts/` has the evaluation scripts used for TACO), and use the project's **Review and audit** panel on new images. A model trained on a few hundred boxes is a starting point: label more, check the dataset again and retrain.
