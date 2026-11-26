#!/usr/bin/env python3
"""Step 3 of the humanizer pipeline: humanized chats -> mlx-lm training files.

  python3 train/build_dataset.py      # reads train/data/humanized.jsonl, writes train.jsonl / valid.jsonl

Every humanized message goes through the same checker the app uses at runtime; a chat with any
problem is reported and left out, so only clean data reaches training. Each sample uses the exact
runtime prompt (Engine.twin_prompt), so the model sees the same input format in production.
"""
import json
import os
import statistics
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "train")]

from curated import curated  # noqa: E402
from engine import CHAT_PLAN, Engine, seed  # noqa: E402
from llm import LLM  # noqa: E402
from store import Store  # noqa: E402

DATA = os.path.join(ROOT, "train", "data")


def main():
    people = curated()
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))
    chats = []  # humanized_batch*.json: [{"id", "a", "b", "messages": [10 strings]}]
    for name in sorted(f for f in os.listdir(DATA) if f.startswith("humanized_batch") and f.endswith(".json")):
        chats += json.load(open(os.path.join(DATA, name)))
    for c in chats:
        c["messages"] = [m if isinstance(m, dict) else {"text": m} for m in c["messages"]]
    train, valid, words, dropped = [], [], [], 0
    for n, c in enumerate(chats):
        a, b = people[c["a"]], people[c["b"]]
        ctx, pair = eng.chat_context(a, b), [a, b]
        history, problems, samples = [], [], []
        for idx, (who, _, _) in enumerate(CHAT_PLAN):
            sp, ot = pair[who], pair[1 - who]
            side = "a" if who == 0 else "b"
            text = c["messages"][idx]["text"].strip()
            probs = eng.check_twin(text, history, side, sp, ot, idx, ctx)
            if len(text.split()) > 35:
                probs.append("long")
            if probs:
                problems.append(f"msg {idx + 1} ({sp['prefs']['name']}): {probs}")
            msgs = eng.twin_prompt(history, side, sp, ot, eng.turn_goal(idx, ctx, ot))
            msgs.append({"role": "assistant", "content": text})
            samples.append({"messages": msgs})
            history.append({"from": side, "text": text})
            words.append(len(text.split()))
        if problems:
            dropped += 1
            print(f"DROP {c['id']}: " + "; ".join(problems))
            continue
        (valid if n % 10 == 9 else train).extend(samples)
    for name, rows in (("train", train), ("valid", valid)):
        with open(os.path.join(DATA, f"{name}.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(chats) - dropped}/{len(chats)} chats kept -> {len(train)} train / {len(valid)} valid samples; "
          f"{statistics.mean(words):.1f} words per message on average")


if __name__ == "__main__":
    main()
