# Conformal labeling evaluation

- Model: owlv2-base-patch16-ensemble; prediction threshold 0.1
- Calibration images: 40, test images: 80
- Predictions on test: 295, objects on test: 93
- Correct share of predictions: 30.5%; objects the detector finds with the right class (IoU >= 0.5): 96.8% (test), 92.0% (calib)

## One fixed calibration/test split

| Target error | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 5.0% | 82 | 6.1% | 82.8% |
| 10.0% | 96 | 16.7% | 86.0% |
| 15.0% | 102 | 19.6% | 88.2% |
| 20.0% | 115 | 26.1% | 91.4% |
| 30.0% | 118 | 27.1% | 92.5% |

## Fixed confidence threshold (baseline, no guarantee)

| Threshold | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 0.3 | 120 | 28.3% | 92.5% |
| 0.5 | 83 | 7.2% | 82.8% |
| 0.7 | 22 | 0.0% | 23.7% |
| 0.9 | 2 | 0.0% | 2.2% |

## 300 random calibration/test re-splits

| Target error | Mean achieved error | 90th percentile | Runs above target | Mean objects covered |
|---|---|---|---|---|
| 5.0% | 4.8% | 12.4% | 40.7% | 51.4% |
| 10.0% | 9.8% | 18.0% | 47.3% | 78.5% |
| 15.0% | 14.6% | 24.8% | 46.3% | 84.1% |
| 20.0% | 20.2% | 31.5% | 51.7% | 87.4% |
| 30.0% | 30.7% | 40.7% | 55.3% | 91.5% |

## Detection quality on the test images

- mAP@[.5:.95]: 0.776; AP50: 0.938; AP75: 0.851 (93 objects; COCO protocol, predictions kept at score >= 0.1)
- Box quality: mean IoU 0.902 over the 86 predictions with score >= 0.3 that match an object (same class, IoU >= 0.5)

| Class | AP@[.5:.95] | AP50 |
|---|---|---|
| boot | 0.692 | 0.780 |
| camera | 0.760 | 0.919 |
| guitar | 0.703 | 1.000 |
| hamburger | 0.906 | 0.981 |
| parrot | 0.906 | 1.000 |
| vehicle registration plate | 0.685 | 0.947 |
