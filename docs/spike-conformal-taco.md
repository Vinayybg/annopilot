# Spike: calibrated auto-accept on TACO

Summary of the first feasibility experiment. Full numbers and caveats are in PLAN.md section 22.3.

- Detector: RF-DETR Small fine-tuned on 825 TACO images (9 class groups), validation mAP@[.5:.95] about 0.34.
- Method: conformal labeling (p-values from a human-labeled calibration split, Benjamini-Hochberg at the target error level).
- Result: over 300 random re-splits, mean achieved error matched the target at 5, 10, 15, 20 and 30 percent; single runs vary (90th percentile above target).
- Yield: 8 percent of objects auto-labeled at a 10 percent error target, 17 percent at 20 percent. Effort savings therefore also need confirm-and-correct routing.
