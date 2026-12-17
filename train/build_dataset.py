#!/usr/bin/env python3
"""Step 3 of the humanizer pipeline: humanized chats -> mlx-lm training files.

  python3 train/build_dataset.py      # reads train/data/humanized_batch*.json, writes train.jsonl / valid.jsonl

Every humanized message goes through the same checker the app uses at runtime; a chat with any
problem is reported and left out, so only clean data reaches training. Each sample uses the exact
runtime prompt (Engine.twin_prompt), so the model sees the same input format in production.

Two dataset-level checks stop the build (they are also unit tests, tests/test_dataset.py):
- repetition: no sentence of 3+ words appears more than REPEAT_LIMIT times across all chats, so the model
  doesn't learn stock phrases as templates (meet invitations that name the planned venue are exempt: the
  place and time are facts every chat must state);
- leakage: validation is every chat with a held-out persona (VALID_PERSONAS), and no validation message may be a
  near copy of a training message, so validation loss measures chats with people the model never saw.
"""
import collections
import difflib
import json
import os
import re
import statistics
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "train")]

from curated import curated  # noqa: E402
from engine import CHAT_PLAN, Engine, seed  # noqa: E402
from llm import LLM  # noqa: E402
from store import Store  # noqa: E402
from world import VENUES  # noqa: E402

DATA = os.path.join(ROOT, "train", "data")
REPEAT_LIMIT = 8                  # about 1% of the ~800 messages
LEAK_RATIO = 0.9                  # difflib similarity at which a valid message counts as a copy of a train message
# Held out for validation: one warm, one dry, one energetic texter; two of them with incomplete profiles.
VALID_PERSONAS = {"tr_malik", "tr_tess", "tr_diego"}


def load_chats():
    chats = []  # humanized_batch*.json: [{"id", "a", "b", "messages": [10 strings]}]
    for name in sorted(f for f in os.listdir(DATA) if f.startswith("humanized_batch") and f.endswith(".json")):
        with open(os.path.join(DATA, name)) as f:
            chats += json.load(f)
    for c in chats:
        c["messages"] = [m if isinstance(m, dict) else {"text": m} for m in c["messages"]]
    return chats


def is_valid(chat):
    return chat["a"] in VALID_PERSONAS or chat["b"] in VALID_PERSONAS


def norm(text):
    return re.sub(r"[^a-z0-9' ]+", "", text.lower().replace("’", "'")).strip()


def sentences(text):
    return [s for s in re.split(r"(?<=[.!?])\s+", text.strip()) if s]


def repetition_problems(chats, limit=REPEAT_LIMIT):
    """Sentences (3+ words) used more than `limit` times, most repeated first: [(sentence, count)]."""
    venues = [norm(v["name"]) for v in VENUES]
    counts = collections.Counter()
    for c in chats:
        for m in c["messages"]:
            for s in sentences(m["text"]):
                k = norm(s)
                if len(k.split()) >= 3 and not any(v in k for v in venues):
                    counts[k] += 1
    return [(k, n) for k, n in counts.most_common() if n > limit]


def leak_problems(chats, ratio=LEAK_RATIO):
    """Validation messages that are near copies of training messages: [(valid chat, msg no, text, train text)]."""
    train = [norm(m["text"]) for c in chats if not is_valid(c) for m in c["messages"]]
    train = [t for t in train if len(t.split()) >= 3]
    out = []
    for c in chats:
        if not is_valid(c):
            continue
        for i, m in enumerate(c["messages"]):
            v = norm(m["text"])
            if len(v.split()) < 3:
                continue
            for t in train:
                sm = difflib.SequenceMatcher(None, v, t)
                if sm.real_quick_ratio() >= ratio and sm.quick_ratio() >= ratio and sm.ratio() >= ratio:
                    out.append((c["id"], i + 1, m["text"], t))
                    break
    return out


def main():
    people = curated()
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))
    chats = load_chats()

    stop = False
    for k, n in repetition_problems(chats):
        stop = True
        print(f"REPEATED {n}x (limit {REPEAT_LIMIT}): {k}")
    for cid, i, text, t in leak_problems(chats):
        stop = True
        print(f"LEAK {cid} msg {i}: {text!r} ~ train: {t!r}")
    if stop:
        sys.exit("Dataset checks failed: vary the repeated lines / fix the leaks above, then rebuild.")

    train, valid, words, dropped = [], [], [], 0
    for c in chats:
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
        (valid if is_valid(c) else train).extend(samples)
    for name, rows in (("train", train), ("valid", valid)):
        with open(os.path.join(DATA, f"{name}.jsonl"), "w") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
    print(f"{len(chats) - dropped}/{len(chats)} chats kept -> {len(train)} train / {len(valid)} valid samples "
          f"(valid personas: {', '.join(sorted(VALID_PERSONAS))}); {statistics.mean(words):.1f} words per message on average")


if __name__ == "__main__":
    main()
