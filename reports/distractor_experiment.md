# Confuser labels on the audited boxes

92 audited boxes. A box is dropped when the best-scoring overlapping prediction (IoU >= 0.5) carries a confuser label instead of a project label.

| Confuser labels | Wrong boxes dropped | Correct boxes dropped | Wrong left | Boxes left | Error rate after |
|---|---|---|---|---|---|
| none (as audited) | 0 | 0 | 16 | 92 | 17.4% |
| ukulele | 0 | 0 | 16 | 92 | 17.4% |
| banjo | 0 | 0 | 16 | 92 | 17.4% |
| toucan | 0 | 0 | 16 | 92 | 17.4% |
| sandwich | 1 | 4 | 15 | 87 | 17.2% |
| shoe | 0 | 0 | 16 | 92 | 17.4% |
| all five | 1 | 4 | 15 | 87 | 17.2% |

Caveat: the confuser labels were chosen after seeing the audit errors, so the result is optimistic. It shows that the idea can work, not how much it would help on new data.

## Result: the idea does not work on this data

The error rate barely moves (17.4% to 17.2%). The raw scores in `distractor_raw.json` show why:

- For the wrong guitar, boot, camera and plate boxes no confuser label produced any overlapping prediction. The model is confident in the project label (guitar 0.84 and 0.66 on two wrong boxes), so a new label has nothing to take over.
- The wrong parrot box had a weak toucan prediction (0.27) against parrot at 0.86; a confuser does not beat a confident project label.
- Sandwich removed one wrong hamburger box (sandwich 0.60 against hamburger 0.08), but sandwich also won on 4 correct hamburgers (0.64 to 0.67). Near-synonym confusers remove correct boxes too.

Several of the 16 errors are boxes that cut off part of the object or are too large; these are errors of the box, which a label cannot fix.

Conclusion: look-alike errors of the open-vocabulary model are mostly confident, so extra labels are not a remedy. Human review of the auto-accepted boxes is still needed.
