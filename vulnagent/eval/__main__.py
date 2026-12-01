"""python -m vulnagent.eval data/runs/   (or a single .json file)"""

import sys
from pathlib import Path

from vulnagent.data import load_trajectory
from vulnagent.eval.score import score_run

COLUMNS = [("run", "run_id"), ("mode", "mode"), ("TP", "true_positives"), ("FP", "false_positives"),
           ("missed", "missed"), ("decoys rejected", "decoys_rejected"), ("approvals", "approvals_asked"),
           ("reviews", "reviews_asked"), ("human secs", "approval_seconds"), ("patch ok", "patch_passed_tests")]


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__)
        return 2
    paths: list[Path] = []
    for arg in argv:
        p = Path(arg)
        paths += sorted(p.glob("*.json")) if p.is_dir() else [p]
    if not paths:
        print("no trajectory files found")
        return 1
    rows = [[str(getattr(score_run(load_trajectory(p)), attr)) for _, attr in COLUMNS] for p in paths]
    header = [name for name, _ in COLUMNS]
    widths = [max(len(r[i]) for r in [header, *rows]) for i in range(len(header))]
    for r in [header, *rows]:
        print("  ".join(cell.ljust(w) for cell, w in zip(r, widths, strict=True)))
    print("\nTP = real bug confirmed, FP = confirmed but not a real bug, missed = real bug not found.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
