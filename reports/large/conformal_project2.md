# Conformal labeling evaluation

- Model: rf-detr-large (checkpoint_best_total.pth); prediction threshold 0.1
- Calibration images: 225, test images: 300
- Predictions on test: 4374, objects on test: 896
- Correct share of predictions: 13.8%; objects the detector finds with the right class (IoU >= 0.5): 67.3% (test), 64.9% (calib)

## One fixed calibration/test split

| Target error | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 5.0% | 0 | n/a | 0.0% |
| 10.0% | 220 | 14.5% | 21.0% |
| 15.0% | 298 | 22.5% | 25.8% |
| 20.0% | 334 | 26.0% | 27.6% |
| 30.0% | 425 | 32.5% | 32.0% |

## Fixed confidence threshold (baseline, no guarantee)

| Threshold | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 0.3 | 816 | 52.0% | 43.8% |
| 0.5 | 443 | 33.6% | 32.8% |
| 0.7 | 287 | 21.3% | 25.2% |
| 0.9 | 123 | 9.8% | 12.4% |

## 300 random calibration/test re-splits

| Target error | Mean achieved error | 90th percentile | Runs above target | Mean objects covered |
|---|---|---|---|---|
| 5.0% | 2.7% | 10.4% | 26.0% | 1.7% |
| 10.0% | 9.4% | 14.6% | 49.7% | 11.4% |
| 15.0% | 14.6% | 19.8% | 48.0% | 20.8% |
| 20.0% | 19.8% | 25.0% | 49.0% | 25.2% |
| 30.0% | 29.9% | 35.2% | 50.3% | 31.3% |

## Detection quality on the test images

- mAP@[.5:.95]: 0.342; AP50: 0.445; AP75: 0.358 (896 objects; COCO protocol, predictions kept at score >= 0.1)
- Box quality: mean IoU 0.882 over the 392 predictions with score >= 0.3 that match an object (same class, IoU >= 0.5)

| Class | AP@[.5:.95] | AP50 |
|---|---|---|
| bag_wrapper | 0.377 | 0.488 |
| bottle | 0.602 | 0.737 |
| can_metal | 0.453 | 0.535 |
| cap_lid | 0.359 | 0.509 |
| carton_paper | 0.340 | 0.388 |
| cigarette | 0.136 | 0.275 |
| cup_container | 0.518 | 0.677 |
| other | 0.047 | 0.101 |
| plastic_misc | 0.241 | 0.290 |
