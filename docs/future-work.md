# Limits and future work

## What AnnoPilot does not do yet

- **Boxes only.** The editor, the AI suggestions and the evaluation use bounding boxes. The database and the COCO export can already carry polygons (`polygon` column, area from the polygon), but the editor cannot draw them and the models do not predict them.
- **No keypoints, tracks or video.** Each image is labelled on its own.
- **Click to box gives a box, not a mask.** The model finds the object's mask and AnnoPilot keeps only its tight box. A box around a thin diagonal object includes a lot of background.
- **One user at a time.** There are no accounts, roles or review queues for several annotators. The audit and the second-rater comparison in `reports/` were done by hand.
- **The trained specialist only knows litter** (TACO classes). For other labels, use the open-vocabulary or the COCO generalist model, or train your own (see `labels-to-model.md`).
- **Training is outside the app.** The export is ready for training, but running the training is a notebook on a GPU, not a button.
- **The conformal guarantee depends on your images looking like the calibration images.** The audit exists to check that, and in our final audit the 10% error target was not met (17.4% wrong).

## Ideas, in the order I would do them

1. Keep the mask from Click to box and export polygons, so that segmentation datasets come out too.
2. Offer a **train** step through a job queue on a machine with a GPU, using the same export script.
3. Several annotators with agreement scores per image (Cohen's kappa is already computed for the second-rater study).
4. Flag likely label mistakes by comparing each human box with the model's prediction (the audit and the two-detector average score are the starting point).
5. Video: carry a box from frame to frame and review only where the tracker is unsure.

## Third-party software

Models, libraries and licences are listed in `THIRD_PARTY.md`: RF-DETR, OWLv2, Segment Anything (all Apache-2.0), and the backend and frontend libraries.
