# Does agreement between two detectors predict right boxes?

RF-DETR Large boxes on the TACO test split, judged against the reference boxes (IoU >= 0.5, same class). 'owl' is the best score OWLv2 gives a box of the same class at IoU >= 0.5.

## Large boxes with score >= 0.1

4374 boxes on 300 images, 603 right (13.8%), 896 reference objects.

| Ranking | AUC | Precision top 100 | top 200 | top 300 | top 400 |
|---|---|---|---|---|---|
| large | 0.837 | 92.0% | 86.0% | 77.7% | 69.2% |
| owl | 0.690 | 73.0% | 69.5% | 62.3% | 55.2% |
| min | 0.693 | 87.0% | 81.0% | 67.7% | 58.5% |
| mean | 0.853 | 95.0% | 88.5% | 79.7% | 69.5% |

AUC of 'min' minus AUC of 'large': -0.144 (95% interval -0.171 to -0.117, 200 resamples of whole images).

AUC of 'mean' minus AUC of 'large': +0.016 (95% interval +0.007 to +0.026, 200 resamples of whole images).

## Large boxes with score >= 0.3

816 boxes on 300 images, 392 right (48.0%), 896 reference objects.

| Ranking | AUC | Precision top 100 | top 200 | top 300 | top 400 |
|---|---|---|---|---|---|
| large | 0.781 | 92.0% | 86.0% | 77.7% | 69.2% |
| owl | 0.705 | 84.0% | 81.0% | 73.3% | 64.0% |
| min | 0.706 | 87.0% | 81.0% | 73.3% | 64.0% |
| mean | 0.813 | 95.0% | 88.5% | 80.7% | 70.8% |

AUC of 'min' minus AUC of 'large': -0.075 (95% interval -0.109 to -0.032, 200 resamples of whole images).

AUC of 'mean' minus AUC of 'large': +0.032 (95% interval +0.017 to +0.052, 200 resamples of whole images).

Note: 'min' and 'mean' were the only combinations tried; none was tuned on this data.
