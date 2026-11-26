#!/usr/bin/env python3
"""Save a humanized batch for the v2 drafts: {draft id: [10 rewritten messages]} -> humanized_batchN.json.

  python3 train/save_humanized.py rewrites.json 5      # -> train/data/humanized_batch5.json

Speakers (a, b) are copied from train/data/drafts_v2.jsonl so they can't be mixed up by hand.
"""
import json
import os
import sys

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data")


def main(src, n):
    drafts = {d["id"]: d for d in map(json.loads, open(os.path.join(DATA, "drafts_v2.jsonl")))}
    rewrites = json.load(open(src))
    out = []
    for cid, msgs in rewrites.items():
        assert len(msgs) == 10, (cid, len(msgs))
        d = drafts[cid]
        out.append({"id": cid, "a": d["a"], "b": d["b"], "messages": msgs})
    with open(os.path.join(DATA, f"humanized_batch{n}.json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"{len(out)} chats -> humanized_batch{n}.json")


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]))
