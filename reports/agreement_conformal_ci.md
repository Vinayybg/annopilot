# Is the gain from the average score real? (objects covered, average minus Large)

Same splits and the same test images for both scores. Differences are in percentage points of all objects.

| Check | Target error | Mean difference | 2.5% to 97.5% of the differences | Share above 0 |
|---|---|---|---|---|
| 300 random re-splits | 5% | +2.2 | -10.6 to +13.9 | 38% |
| 300 random re-splits | 10% | +3.3 | -7.7 to +17.6 | 66% |
| 300 random re-splits | 20% | +2.2 | -0.7 to +5.7 | 92% |
| 400 resamples of the test images (20 re-splits x 20) | 5% | +2.8 | -6.4 to +12.8 | 44% |
| 400 resamples of the test images (20 re-splits x 20) | 10% | +5.9 | -5.6 to +19.6 | 81% |
| 400 resamples of the test images (20 re-splits x 20) | 20% | +2.5 | -1.1 to +7.4 | 86% |

The interval covers the spread between splits (first check) and between test samples (second check); it is not a guarantee for new data from other sources. The calibration images are the same 225 in the second check's resamples of each split.
