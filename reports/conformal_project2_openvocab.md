# Conformal labeling evaluation

- Model: owlv2-base-patch16-ensemble; prediction threshold 0.1
- Calibration images: 225, test images: 300
- Predictions on test: 1675, objects on test: 896
- Correct share of predictions: 18.0%; objects the detector finds with the right class (IoU >= 0.5): 33.6% (test), 37.1% (calib)

## One fixed calibration/test split

| Target error | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 5.0% | 0 | n/a | 0.0% |
| 10.0% | 0 | n/a | 0.0% |
| 15.0% | 22 | 36.4% | 1.6% |
| 20.0% | 52 | 23.1% | 4.5% |
| 30.0% | 170 | 31.8% | 12.9% |

## Fixed confidence threshold (baseline, no guarantee)

| Threshold | Auto-accepted | Achieved error | Objects covered |
|---|---|---|---|
| 0.3 | 305 | 42.0% | 19.8% |
| 0.5 | 89 | 25.8% | 7.4% |
| 0.7 | 18 | 38.9% | 1.2% |
| 0.9 | 0 | n/a | 0.0% |

## 300 random calibration/test re-splits

| Target error | Mean achieved error | 90th percentile | Runs above target | Mean objects covered |
|---|---|---|---|---|
| 5.0% | 0.2% | 0.0% | 0.3% | 0.0% |
| 10.0% | 1.5% | 0.0% | 3.7% | 0.1% |
| 15.0% | 5.8% | 32.6% | 16.3% | 0.6% |
| 20.0% | 12.0% | 32.7% | 38.3% | 2.3% |
| 30.0% | 27.9% | 38.2% | 55.0% | 11.1% |

## Detection quality on the test images

- mAP@[.5:.95]: 0.171; AP50: 0.240; AP75: 0.178 (896 objects; COCO protocol, predictions kept at score >= 0.1)
- Box quality: mean IoU 0.873 over the 177 predictions with score >= 0.3 that match an object (same class, IoU >= 0.5)

| Class | AP@[.5:.95] | AP50 |
|---|---|---|
| bag_wrapper | 0.187 | 0.271 |
| bottle | 0.486 | 0.644 |
| can_metal | 0.239 | 0.325 |
| cap_lid | 0.121 | 0.217 |
| carton_paper | 0.156 | 0.191 |
| cigarette | 0.058 | 0.085 |
| cup_container | 0.261 | 0.383 |
| other | 0.000 | 0.000 |
| plastic_misc | 0.028 | 0.041 |
