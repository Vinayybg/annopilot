"""Make blind check sheets for a second rater of the audit (read only, writes files).

Run inside the API container:

    Get-Content scripts\\second_rater_sheets.py | docker compose exec -T api python - 15

Picks every box the first rater judged wrong (final verdict) plus 20 random boxes judged correct,
shuffles them and writes

    /reports/second_rater/sheets.pdf   one page per box, no verdict shown (give this to the rater)
    /reports/second_rater/key.csv      number, class, image, first verdict (keep this away from the rater)

The second rater writes "number: C" or "number: W" for every page; the key is only used afterwards.
"""

import csv
import random
import sys
from pathlib import Path

from PIL import Image as PILImage
from PIL import ImageDraw, ImageFont, ImageOps
from sqlalchemy import select

from app.db import SessionLocal
from app.models import Annotation, AnnotationEvent, Image, LabelClass
from app.storage import get_storage

project = int(sys.argv[1])
n_correct = 20
out_dir = Path("/reports/second_rater")
out_dir.mkdir(parents=True, exist_ok=True)

storage = get_storage()
W = 1100


def font(size: int):
    return ImageFont.load_default(size=size)


items = []
with SessionLocal() as db:
    events = db.scalars(
        select(AnnotationEvent)
        .where(AnnotationEvent.project_id == project, AnnotationEvent.action == "audit")
        .order_by(AnnotationEvent.id)
    ).all()
    final = {}
    for e in events:
        final[e.annotation_id] = e.data["verdict"]
    for ann_id, verdict in final.items():
        a = db.get(Annotation, ann_id)
        im = db.get(Image, a.image_id)
        cls = db.get(LabelClass, a.class_id).name
        items.append(
            (ann_id, verdict, cls, im, (a.bbox_x, a.bbox_y, a.bbox_w, a.bbox_h))
        )

    rng = random.Random(7)
    wrong = [i for i in items if i[1] == "incorrect"]
    right = [i for i in items if i[1] != "incorrect"]
    chosen = wrong + rng.sample(right, n_correct)
    rng.shuffle(chosen)

    pages = []
    rows = []
    intro = PILImage.new("RGB", (W, 700), "white")
    d = ImageDraw.Draw(intro)
    d.text((40, 40), "Second check of auto-labelled boxes", fill="black", font=font(40))
    text = [
        f"There are {len(chosen)} pages. Each page shows one photo with ONE red box and a class name.",
        "",
        "Write C (correct) or W (wrong) for every page, like:   1: C   2: W   3: C ...",
        "",
        "C = the class name is right AND the box goes around the whole object.",
        "W = a different object, OR the box cuts off part of the object,",
        "    OR the box is much bigger than the object.",
        "If you are not sure: W.",
        "",
        "Judge only the object inside the red box. Do not look at anything else on the photo.",
    ]
    y = 140
    for line in text:
        d.text((40, y), line, fill="black", font=font(26))
        y += 44
    pages.append(intro)

    for n, (ann_id, verdict, cls, im, (x, y0, w, h)) in enumerate(chosen, 1):
        path = storage.image_path(im.project_id, im.sha256, im.ext)
        with PILImage.open(path) as raw:
            img = ImageOps.exif_transpose(raw).convert("RGB")
        scale = min(1.0, 1000 / max(img.size))
        img = img.resize(
            (max(1, round(img.width * scale)), max(1, round(img.height * scale)))
        )
        dd = ImageDraw.Draw(img)
        box = [x * scale, y0 * scale, (x + w) * scale, (y0 + h) * scale]
        dd.rectangle(box, outline=(230, 20, 60), width=5)
        page = PILImage.new("RGB", (W, img.height + 130), "white")
        pd = ImageDraw.Draw(page)
        pd.text((40, 25), f"{n}.  Class: {cls}", fill="black", font=font(46))
        page.paste(img, ((W - img.width) // 2, 110))
        pages.append(page)
        rows.append((n, ann_id, cls, im.filename, verdict))

pages[0].save(
    out_dir / "sheets.pdf", save_all=True, append_images=pages[1:], resolution=100
)
with open(out_dir / "key.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f)
    wr.writerow(["number", "annotation_id", "class", "image", "first_rater"])
    wr.writerows(rows)
print(f"{len(chosen)} pages ({len(wrong)} judged wrong, {n_correct} judged correct)")
print("written /reports/second_rater/sheets.pdf and key.csv")
