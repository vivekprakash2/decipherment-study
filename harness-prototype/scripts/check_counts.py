"""Check the run and cell counts written in the docs against the Slurm grids.

    python3 scripts/check_counts.py            # from harness-prototype/, docs in ../docs and docs/

Counts come from the grid files (slurm/pilot_axes_grid.tsv and
slurm/pilot_axes_seeds45_grid.tsv). Every "N runs" or "N cells" in the markdown
docs that is not one of the counts derived here is listed, so a stale number
(for example "78 runs" after the grid grew to 111) shows up. Estimates such as
"about 100 runs" are skipped. Exit code 1 if anything is listed.
"""
import csv
import re
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def read(path):
    with open(path, newline="") as f:
        return list(csv.DictReader(f, delimiter="\t"))


def counts(rows):
    runs, cells = defaultdict(int), defaultdict(set)
    for r in rows:
        runs[r["axis"]] += 1
        cells[r["axis"]].add((r["dataset"], r["cell"]))
    return runs, cells


def derived():
    g1 = read(ROOT / "slurm" / "pilot_axes_grid.tsv")
    g2 = read(ROOT / "slurm" / "pilot_axes_seeds45_grid.tsv")
    r1, c1 = counts(g1)
    r2, c2 = counts(g2)
    cells2 = set().union(*c2.values())
    cells1 = set().union(*c1.values())
    pilot_cells = len(cells2 - cells1)  # in the seeds 4-5 grid only: seeds 1-3 came from the damage pilot
    facts = {
        "grid 1 runs": len(g1),
        "grid 2 runs": len(g2),
        "sweep runs done (sign values + damage)": r1["sign_values"] + r1["damage"] + len(g2),
        "grid 1 cells": len(cells1),
        "seeds 4-5 cells": len(cells2),
        "pilot cells": pilot_cells,
        "pilot runs": pilot_cells * 3,
        "sweep + pilot runs": r1["sign_values"] + r1["damage"] + len(g2) + pilot_cells * 3,
        "not yet run (size + relatedness)": r1["size"] + r1["relatedness"],
    }
    for axis in r1:
        facts[f"{axis} runs (grid 1)"] = r1[axis]
        facts[f"{axis} cells (grid 1)"] = len(c1[axis])
    for axis in r2:
        facts[f"{axis} runs (seeds 4-5)"] = r2[axis]
        facts[f"{axis} cells (seeds 4-5)"] = len(c2[axis])
    facts["sign values + damage runs, seeds 1-3"] = r1["sign_values"] + r1["damage"]
    return facts


PATTERN = re.compile(r"(?<![\w.])(\d+) (?:sweep |CPU |GPU )?(runs|cells)\b")
SKIP_BEFORE = re.compile(r"(about|roughly|around|up to|nearly|~)\s*$", re.I)


def main():
    facts = derived()
    print("Derived from the grids:")
    for k, v in facts.items():
        print(f"  {v:>4}  {k}")
    # 15 = the damage pilot (5 cells x 3 seeds); 18 = the segmentation sweep (6 levels x 3 seeds);
    # 100 = the proposal's planned Core tier. These are not in the grids.
    facts["sign values + damage cells, seeds 1-3"] = len(
        [1 for r in read(ROOT / "slurm" / "pilot_axes_grid.tsv") if r["seed"] == "1" and r["axis"] in ("sign_values", "damage")]
    )
    allowed = set(facts.values()) | {1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 12, 15, 18, 24, 100}
    docs = sorted((ROOT.parent / "docs").glob("*.md")) + sorted((ROOT / "docs").glob("*.md"))
    bad = []
    for path in docs:
        for i, line in enumerate(path.read_text().splitlines(), 1):
            for m in PATTERN.finditer(line):
                if SKIP_BEFORE.search(line[: m.start()]):
                    continue
                if int(m.group(1)) not in allowed:
                    bad.append((path.relative_to(ROOT.parent), i, m.group(0)))
    five_seed = re.compile(r"(\d+) cells with 5 seeds")
    for path in docs:
        for i, line in enumerate(path.read_text().splitlines(), 1):
            for m in five_seed.finditer(line):
                if int(m.group(1)) != facts["seeds 4-5 cells"]:
                    bad.append((path.relative_to(ROOT.parent), i, m.group(0) + f" (the grids give {facts['seeds 4-5 cells']})"))
    print("\nNumbers in the docs that are not a derived count:" if bad else "\nAll run and cell counts in the docs match.")
    for p, i, t in bad:
        print(f"  {p}:{i}: {t}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
