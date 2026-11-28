# User study results

Time is the sum of the gaps between logged actions; gaps over 90 s count as breaks and are left out. Quality is measured against the reference labels (a box is right if it has the reference class and IoU >= 0.5).

## Per project

| Participant | Order | Batch | Condition | Images | Boxes | Seconds | s/image | Precision | Recall | F1 | Mean IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P1 | 1 | A | manual | 10 | 10 | 292 | 29.2 | 50.0% | 17.9% | 26.3% | 0.66 |
| P1 | 2 | B | assisted | 10 | 29 | 1039 | 103.9 | 58.6% | 54.8% | 56.7% | 0.85 |
| P2 | 1 | A | assisted | 10 | 25 | 490 | 49.0 | 36.0% | 32.1% | 34.0% | 0.81 |
| P2 | 2 | B | manual | 10 | 30 | 352 | 35.2 | 40.0% | 38.7% | 39.3% | 0.79 |

## Manual vs assisted

| | Manual | Assisted |
|---|---|---|
| Projects | 2 | 2 |
| Images | 20 | 20 |
| Seconds per image | 32.2 | 76.4 |
| Precision | 42.5% | 48.1% |
| Recall | 28.8% | 44.1% |
| F1 | 34.3% | 46.0% |

**Time saved with assistance: -137.2%** (seconds per image, pooled over all participants).

Faster with assistance: 0 of 2 participants.

| Participant | Manual s/image | Assisted s/image | Saved |
|---|---|---|---|
| P1 | 29.2 | 103.9 | -255.4% |
| P2 | 35.2 | 49.0 | -39.2% |

## Check these projects

- study-P1-second: 1 images still have unreviewed suggestions.
