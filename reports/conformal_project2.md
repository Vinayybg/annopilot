# Conformal labeling evaluation

- Model: rf-detr-small (checkpoint_best_total.pth); prediction threshold 0.1
- Calibration images: 225, test images: 300
- Predictions on test: 6703, objects on test: 896
- Correct share of predictions: 9.4%; objects the detector finds with the right class (IoU >= 0.5): 70.3% (test), 66.5% (calib)

## One fixed calibration/test split

| Target error | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 5.0% | 38 | 5.3% | 4.0% |
| 10.0% | 159 | 20.1% | 14.2% |
| 15.0% | 167 | 20.4% | 14.8% |
| 20.0% | 236 | 25.4% | 19.6% |
| 30.0% | 306 | 31.4% | 23.4% |

## Fixed confidence threshold (baseline, no guarantee)

| Threshold | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 0.3 | 877 | 59.2% | 40.0% |
| 0.5 | 317 | 32.8% | 23.8% |
| 0.7 | 161 | 19.9% | 14.4% |
| 0.9 | 26 | 3.8% | 2.8% |

## 300 random calibration/test re-splits

| Target error | Mean achieved error | 90th percentile | Runs above target | Mean objects covered |
|---|---|---|---|---|
| 5.0% | 3.5% | 10.9% | 30.7% | 2.5% |
| 10.0% | 9.0% | 15.4% | 45.3% | 7.9% |
| 15.0% | 14.4% | 20.7% | 45.3% | 12.6% |
| 20.0% | 19.3% | 25.5% | 47.3% | 16.8% |
| 30.0% | 29.7% | 35.4% | 48.0% | 24.1% |

## Detection quality on the test images

- mAP@[.5:.95]: 0.299; AP50: 0.392; AP75: 0.320 (896 objects; COCO protocol, predictions kept at score >= 0.1)
- Box quality: mean IoU 0.884 over the 358 predictions with score >= 0.3 that match an object (same class, IoU >= 0.5)

| Class | AP@[.5:.95] | AP50 |
|---|---|---|
| bag_wrapper | 0.321 | 0.426 |
| bottle | 0.544 | 0.662 |
| can_metal | 0.433 | 0.514 |
| cap_lid | 0.258 | 0.370 |
| carton_paper | 0.379 | 0.463 |
| cigarette | 0.092 | 0.197 |
| cup_container | 0.424 | 0.548 |
| other | 0.045 | 0.086 |
| plastic_misc | 0.197 | 0.265 |
