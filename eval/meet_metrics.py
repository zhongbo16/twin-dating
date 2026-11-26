"""North star: after meeting, how many pairs both still want to know each other (yes or maybe).

    python3 eval/meet_metrics.py                 # reads app/data/db.json
    python3 eval/meet_metrics.py path/to/db.json

Prints aggregate counts only: no names, no individual answers.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))

from engine import meet_metrics  # noqa: E402

path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "app", "data", "db.json")
with open(path) as f:
    m = meet_metrics(json.load(f))

show = lambda v: "n/a (no pairs yet)" if v is None else f"{v}%"  # noqa: E731
print(f"North star (both still want to know each other): {show(m['north_star_pct'])}"
      f"  over {m['pairs_both_checked_in']} pairs where both checked in")
print(f"Both said yes: {show(m['both_yes_pct'])}")
print(f"Felt different from what the twins' chat suggested: {show(m['felt_different_pct'])}")
print(json.dumps(m, indent=2))
