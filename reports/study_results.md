# User study results

Time is the sum of the gaps between logged actions; gaps over 90 s count as breaks and are left out. Quality is measured against the reference labels (a box is right if it has the reference class and IoU >= 0.5).

## Per project

| Participant | Order | Batch | Condition | Images | Boxes | Seconds | s/image | Precision | Recall | F1 | Mean IoU |
|---|---|---|---|---|---|---|---|---|---|---|---|
| P1 | 1 | A | manual | 10 | 10 | 292 | 29.2 | 50.0% | 17.9% | 26.3% | 0.66 |
| P1 | 2 | B | assisted | 10 | 29 | 1039 | 103.9 | 58.6% | 54.8% | 56.7% | 0.85 |
| P2 | 1 | A | assisted | 10 | 25 | 490 | 49.0 | 36.0% | 32.1% | 34.0% | 0.81 |
| P2 | 2 | B | manual | 10 | 30 | 352 | 35.2 | 40.0% | 38.7% | 39.3% | 0.79 |
| P3 | 1 | B | manual | 10 | 29 | 207 | 20.7 | 41.4% | 38.7% | 40.0% | 0.78 |
| P3 | 2 | A | assisted | 10 | 23 | 349 | 34.9 | 39.1% | 32.1% | 35.3% | 0.77 |
| P4 | 1 | B | assisted | 10 | 26 | 183 | 18.3 | 53.8% | 45.2% | 49.1% | 0.90 |
| P4 | 2 | A | manual | 10 | 20 | 114 | 11.4 | 15.0% | 10.7% | 12.5% | 0.65 |

## Manual vs assisted

| | Manual | Assisted |
|---|---|---|
| Projects | 4 | 4 |
| Images | 40 | 40 |
| Seconds per image | 24.1 | 51.5 |
| Precision | 36.0% | 47.6% |
| Recall | 27.1% | 41.5% |
| F1 | 30.9% | 44.3% |

**Time saved with assistance: -113.4%** (seconds per image, pooled over all participants).

Faster with assistance: 0 of 4 participants.

| Participant | Manual s/image | Assisted s/image | Saved |
|---|---|---|---|
| P1 | 29.2 | 103.9 | -255.4% |
| P2 | 35.2 | 49.0 | -39.2% |
| P3 | 20.7 | 34.9 | -68.6% |
| P4 | 11.4 | 18.3 | -60.1% |

## Check these projects

- study-P1-second: 1 images still have unreviewed suggestions.
- study-P3-second: 9 images still have unreviewed suggestions.
- study-P4-first: 10 images still have unreviewed suggestions.
