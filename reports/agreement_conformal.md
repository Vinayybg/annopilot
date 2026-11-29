# Conformal auto-accept: Large score versus average of Large and OWLv2

525 TACO images (225 calibration size), 300 random re-splits (same seed for both scores, same re-splits). Error = share of wrong boxes among the auto-accepted ones; covered = right auto-accepted boxes as a share of all objects.

| Target error | Score | Mean error | Runs above target | Mean objects covered |
|---|---|---|---|---|
| 5% | Large | 2.9% | 27% | 2.0% |
| 5% | average | 3.9% | 45% | 4.6% |
| 10% | Large | 9.8% | 54% | 12.4% |
| 10% | average | 9.6% | 49% | 15.5% |
| 20% | Large | 20.0% | 49% | 25.5% |
| 20% | average | 19.9% | 45% | 27.4% |

The average score needs OWLv2 as well, which costs about 8 s more per image on a CPU.

The gain is an average over the re-splits. See `agreement_conformal_ci.md`: at the 10% target it is positive in only about two thirds of the re-splits.
