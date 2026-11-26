#!/usr/bin/env python3
"""Step 1 of the humanizer pipeline: the local model drafts first chats between the 10 curated personas.

  python3 train/draft_local.py            # 13 pairs x 3 chats = 39 drafts -> train/data/drafts.jsonl

Each draft keeps the plan (who says what, the goal of each turn, the meet plan) so the humanizer pass
can rewrite the wording without changing facts, order or the planned meetup.
"""
import json
import os
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "train")]

from curated import curated  # noqa: E402
from engine import CHAT_PLAN, Engine, seed  # noqa: E402
from llm import LLM  # noqa: E402
from personas import compatible  # noqa: E402
from store import Store  # noqa: E402

DATA = os.path.join(ROOT, "train", "data")


def main(per_pair=3):
    os.makedirs(DATA, exist_ok=True)
    people = curated()
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:11434", "llama3.2:3b"))
    if not eng.llm.status()["ok"]:
        sys.exit("Local model not ready")
    ids = sorted(people)
    pairs = [(people[a], people[b]) for i, a in enumerate(ids) for b in ids[i + 1:] if compatible(people[a], people[b])]
    print(f"{len(pairs)} compatible pairs -> {len(pairs) * per_pair} drafts", flush=True)
    out, n, t0 = open(os.path.join(DATA, "drafts.jsonl"), "w"), 0, time.time()
    for a, b in pairs:
        for k in range(per_pair):
            x, y = (a, b) if k % 2 == 0 else (b, a)  # take turns opening
            ctx = eng.chat_context(x, y)
            history, msgs, people_xy = [], [], [x, y]
            for idx, (who, _, _) in enumerate(CHAT_PLAN):
                sp, ot = people_xy[who], people_xy[1 - who]
                side = "a" if who == 0 else "b"
                text, qa = eng._twin_line(history, side, sp, ot, idx, ctx)
                history.append({"from": side, "text": text})
                msgs.append({"from": side, "speaker": sp["prefs"]["name"], "goal": eng.turn_goal(idx, ctx, ot),
                             "text": text, "flags": qa["first"], "fallback": qa["fallback"]})
            n += 1
            out.write(json.dumps({"id": f"c{n:02d}", "a": x["id"], "b": y["id"],
                                  "names": [x["prefs"]["name"], y["prefs"]["name"]],
                                  "meet": ctx["meet_text"], "messages": msgs}, ensure_ascii=False) + "\n")
            out.flush()
            print(f"  c{n:02d} {x['prefs']['name']} & {y['prefs']['name']} ({time.time() - t0:.0f}s)", flush=True)
    out.close()


if __name__ == "__main__":
    main()
