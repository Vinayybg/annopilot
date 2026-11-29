#!/usr/bin/env python3
"""Agreement between the first rater and the second rater of the audit (standard library only).

    python scripts/second_rater_agreement.py

Reads reports/second_rater/key.csv and answers.txt ("1: C 2: W ..."), writes agreement.md.
"""

import csv
import re
from pathlib import Path

d = Path(__file__).resolve().parent.parent / "reports" / "second_rater"
ans = {
    int(n): v
    for n, v in re.findall(r"(\d+):\s*([CW])", (d / "answers.txt").read_text())
}
rows = list(csv.DictReader(open(d / "key.csv", encoding="utf-8")))

pairs = []
for r in rows:
    first = "W" if r["first_rater"] == "incorrect" else "C"
    pairs.append(
        (int(r["number"]), r["class"], r["image"], first, ans[int(r["number"])])
    )

n = len(pairs)
tab = {
    (f, s): sum(1 for p in pairs if p[3] == f and p[4] == s) for f in "CW" for s in "CW"
}
agree = tab[("C", "C")] + tab[("W", "W")]
po = agree / n
pf = (tab[("W", "C")] + tab[("W", "W")]) / n
ps = (tab[("C", "W")] + tab[("W", "W")]) / n
pe = pf * ps + (1 - pf) * (1 - ps)
kappa = (po - pe) / (1 - pe)
first_wrong = tab[("W", "C")] + tab[("W", "W")]
first_right = tab[("C", "C")] + tab[("C", "W")]
flag_rate = tab[("C", "W")] / first_right

lines = [
    "# Second rater of the audit",
    "",
    (
        f"{n} boxes: all {first_wrong} boxes the first rater judged wrong plus {first_right} "
        "random boxes judged correct, shown in random order without any verdict. "
        "Same rule for both raters: correct = right class and the box surrounds the whole "
        "object; wrong = different object, box cuts off part of the object or is much too big; "
        "unsure = wrong."
    ),
    "",
    "| First rater \\ second rater | Correct | Wrong |",
    "|---|---|---|",
    f"| Correct | {tab[('C', 'C')]} | {tab[('C', 'W')]} |",
    f"| Wrong | {tab[('W', 'C')]} | {tab[('W', 'W')]} |",
    "",
    f"Agreement {agree} of {n} ({100 * po:.1f}%), Cohen's kappa {kappa:.2f}.",
    "",
    (
        f"The second rater agreed with {tab[('W', 'W')]} of the {first_wrong} boxes judged wrong "
        f"and called {tab[('C', 'W')]} of the {first_right} boxes judged correct wrong "
        f"({100 * flag_rate:.0f}%)."
    ),
    "",
    "Limits: the sample is not random (it contains all wrong boxes), so kappa is for this "
    "sample only. The second rater had no practice and judged each box once.",
    "",
    "## Boxes where the two raters disagree",
    "",
    "| Number | Class | Image | First | Second |",
    "|---|---|---|---|---|",
]
for num, cls, img, f, s in pairs:
    if f != s:
        lines.append(f"| {num} | {cls} | {img} | {f} | {s} |")
(d / "agreement.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines))
