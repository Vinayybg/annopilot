# Time per image (CPU)

15 images, labels used for open models: bottle, cup.

| Model | Route | Median s | Mean s | Max s |
|---|---|---|---|---|
| rf-detr-large (checkpoint_best_total.pth) | specialist | 3.54 | 3.83 | 7.35 |
| owlv2-base-patch16-ensemble | open-vocab | 7.93 | 7.81 | 11.44 |
| rf-detr-medium (COCO, 80 classes) | generalist | 3.54 | 3.78 | 5.27 |
