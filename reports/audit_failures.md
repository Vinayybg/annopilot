# Audit failures, project 15

92 audited boxes, 16 wrong (17.4%). The final verdict of each box counts.

## Error rate per class

| Class | Audited | Wrong | Error rate |
|---|---|---|---|
| guitar | 14 | 4 | 28.6% |
| parrot | 18 | 4 | 22.2% |
| boot | 20 | 4 | 20.0% |
| camera | 12 | 2 | 16.7% |
| hamburger | 13 | 1 | 7.7% |
| vehicle registration plate | 15 | 1 | 6.7% |

## Do model scores separate right from wrong boxes?

| | Boxes | Median score |
|---|---|---|
| Correct | 76 | 0.627 |
| Wrong | 16 | 0.532 |

Split at the median score (0.615): 12 of 46 wrong below, 4 of 46 wrong at or above.

## The wrong boxes

| Class | Score | Image |
|---|---|---|
| boot | 0.488 | 0768715f98bd7563.jpg |
| boot | 0.442 | 1050b3c3f36090a3.jpg |
| boot | 0.548 | 1050b3c3f36090a3.jpg |
| boot | 0.410 | f1903b24f08c1216.jpg |
| camera | 0.447 | 35e49214017c6b2e.jpg |
| camera | 0.532 | e0358db1ce71ea9e.jpg |
| guitar | 0.609 | 602bd54889b3158b.jpg |
| guitar | 0.838 | 8197f7ca335b294a.jpg |
| guitar | 0.428 | a8b164235b631065.jpg |
| guitar | 0.662 | c431603fbfc7540d.jpg |
| hamburger | 0.455 | 21fc4e8315a8857b.jpg |
| parrot | 0.887 | 183b38b50e5f05ef.jpg |
| parrot | 0.599 | 6e58d8b2c269091b.jpg |
| parrot | 0.532 | 6f2d35bd5730e668.jpg |
| parrot | 0.863 | e33c707d217e3778.jpg |
| vehicle registration plate | 0.414 | f1903b24f08c1216.jpg |
