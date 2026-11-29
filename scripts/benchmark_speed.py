#!/usr/bin/env python3
"""Time one /predict call per image for each model loaded in the model service.

Run inside the api container (it can reach the model service):

    docker compose exec api python /app/scripts/benchmark_speed.py --n 15

Writes reports/speed.md (mounted as /reports). The first call per model is a warm-up and
is not counted. Times include image upload and JSON parsing, not the browser.
"""

import argparse
import os
import statistics
import time
from pathlib import Path

import httpx

LABELS = [
    "bottle",
    "cup",
]  # COCO classes, so the generalist can run with the same labels


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=15)
    ap.add_argument("--images", default="/data/storage")
    ap.add_argument("--out", default="/reports/speed.md")
    args = ap.parse_args()

    base = os.environ.get("MODEL_URL", "http://model:8001")
    files = sorted(
        p
        for p in Path(args.images).rglob("*")
        if p.suffix.lower() in {".jpg", ".jpeg", ".png"}
    )
    if len(files) < args.n:
        raise SystemExit(f"Only {len(files)} images found under {args.images}")
    step = len(files) // args.n
    files = files[::step][: args.n]

    with httpx.Client(timeout=300) as client:
        info = client.get(f"{base}/info").json()
        rows = []
        for m in info["models"]:
            params: list[tuple[str, str]] = [("model", m["id"]), ("threshold", "0.1")]
            if m["open_vocab"]:
                params += [("labels", x) for x in LABELS]

            def call(path: Path, params=params) -> float:
                t = time.perf_counter()
                r = client.post(
                    f"{base}/predict",
                    params=params,
                    files={"file": (path.name, path.read_bytes())},
                )
                r.raise_for_status()
                return time.perf_counter() - t

            call(files[0])  # warm-up
            times = [call(p) for p in files]
            rows.append(
                (
                    m["id"],
                    m["name"],
                    statistics.median(times),
                    statistics.mean(times),
                    max(times),
                )
            )
            print(rows[-1], flush=True)

    lines = [
        "# Time per image (CPU)",
        "",
        f"{len(files)} images, labels used for open models: {', '.join(LABELS)}.",
        "",
        "| Model | Route | Median s | Mean s | Max s |",
        "|---|---|---|---|---|",
    ]
    for mid, name, med, mean, mx in rows:
        lines.append(f"| {name} | {mid} | {med:.2f} | {mean:.2f} | {mx:.2f} |")
    Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("written", args.out)


if __name__ == "__main__":
    main()
