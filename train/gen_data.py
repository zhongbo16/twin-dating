#!/usr/bin/env python3
"""Generate twin-chat training data with Kimi as the teacher.

  python3 train/gen_data.py                    # 160 personas, 320 chats -> about 2,900 training samples
  python3 train/gen_data.py --convos 20        # a small trial run

Writes train/data/: personas.json, convos.jsonl (raw chats, resumable), train.jsonl, valid.jsonl.
Every training sample uses the exact prompt the app sends at runtime (Engine.twin_prompt), so the
fine-tuned model sees the same input format in production.
"""
import argparse
import json
import os
import random
import sys
import tempfile
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.join(ROOT, "train"))

from engine import CHAT_PLAN, Engine, seed  # noqa: E402
from kimi import Kimi  # noqa: E402
from llm import LLM  # noqa: E402
from personas import compatible, make_partial, skeleton  # noqa: E402
from store import Store  # noqa: E402
from world import STYLES  # noqa: E402

DATA = os.path.join(ROOT, "train", "data")
RULES = """Rules:
- Each message is written by that person, in the first person, like a real text message. Mostly 8-25 words, never over 35.
- Each person sounds like their texting style, so the two voices are clearly different.
- Reply to what the other person just said before moving on, and ask real follow-up questions.
- Use only the facts listed for each person. Do not invent jobs, family, kids, exes, places, numbers, brands or past events. If a fact isn't listed, stay vague about it.
- Nobody mentions AI, agents, twins or the app. No stage directions, no hashtags, at most one emoji in a few messages.
- Vary how messages start. Avoid cliches like "vibe", "resonate", "on the same page".
- Message 9 must name the exact place and time given in the plan."""


def add_flavor(kimi, batch):
    lines = [f'{i}. {u["prefs"]["name"]}, {u["prefs"]["age"]}, {u["prefs"]["gender"]}, works as a {u["prefs"]["job"]}; '
             f'loves {", ".join(u["prefs"]["interests"])}; values {", ".join(u["prefs"]["values"])}; '
             f'texts like this: {STYLES[u["prefs"]["style"]][1]}' for i, u in enumerate(batch)]
    prompt = ("Invent one small, specific, charming detail for each fictional dating-app user below.\n"
              "- story: a short phrase without a subject about a habit or small recent moment that is very them, "
              "like 'Secretly reorganizes friends' bookshelves by color.' No family members, no exes, no real brands.\n"
              "- about: how they'd describe themselves on a profile, first person, max 12 words, in their texting style.\n\n"
              + "\n".join(lines) + '\n\nReturn JSON: {"people": [{"i": 0, "story": "...", "about": "..."}]} with one entry per person.')
    out = kimi.chat_json([{"role": "user", "content": prompt}], temperature=0.9, max_tokens=8000)
    for item in out.get("people", []):
        i = item.get("i")
        if isinstance(i, int) and 0 <= i < len(batch):
            batch[i]["prefs"]["story"] = str(item.get("story", "")).strip()[:240]
            batch[i]["prefs"]["about"] = str(item.get("about", "")).strip()[:120]


def convo_prompt(eng, a, b, ctx, feedback=None):
    people = [a, b]
    plan = []
    for idx, (who, _, _) in enumerate(CHAT_PLAN):
        sp, ot = people[who], people[1 - who]
        plan.append(f"{idx + 1}. {sp['prefs']['name']}: {eng.turn_goal(idx, ctx, ot)}")

    def block(u, other):
        p = u["prefs"]
        label, desc = STYLES.get(p.get("style") or "warm", STYLES["warm"])
        return (f"{p['name']} texts {label.lower()}: {desc}.\n"
                f"Facts {p['name']} may use (written to them):\n- " + "\n- ".join(eng.twin_facts(u)) +
                f"\nWhat {p['name']} can see on {other['prefs']['name']}'s profile: {eng.glimpse(other)}")
    return ("Write a realistic first chat between two people on a dating app made for slow, comfortable starts.\n\n"
            + block(a, b) + "\n\n" + block(b, a)
            + "\n\nThe chat has exactly 10 messages, in this order:\n" + "\n".join(plan) + "\n\n" + RULES
            + (f"\n\nYour previous attempt had these problems. Fix them: {feedback}" if feedback else "")
            + '\n\nReturn JSON: {"messages": ["message 1", "message 2", "...", "message 10"]}')


def validate(eng, a, b, ctx, msgs):
    if not isinstance(msgs, list) or len(msgs) != len(CHAT_PLAN):
        return None, [f"return exactly {len(CHAT_PLAN)} messages"]
    people, history, problems = [a, b], [], []
    for idx, (who, _, _) in enumerate(CHAT_PLAN):
        sp, ot = people[who], people[1 - who]
        side = "a" if who == 0 else "b"
        text = eng.clean_twin(str(msgs[idx])) or ""
        bad = [p for p in eng.check_twin(text, history, side, sp, ot, idx, ctx)
               if p.split(":")[0] in Engine.HARD or p.split(":")[0] in ("long", "short", "repeat")]
        if len(text.split()) > 38 and "long" not in bad:
            bad.append("long")
        if bad:
            problems.append(f"message {idx + 1}: " + ", ".join(
                Engine.PROBLEM_TEXT[p.split(":")[0]] + (f" ({p.split(':', 1)[1]})" if ":" in p else "") for p in bad))
        history.append({"from": side, "text": text})
    return history, problems


def make_convo(kimi, eng, a, b):
    ctx = eng.chat_context(a, b)
    feedback = None
    for attempt in range(2):
        try:
            out = kimi.chat_json([{"role": "user", "content": convo_prompt(eng, a, b, ctx, feedback)}], temperature=0.9, max_tokens=6000)
        except Exception as e:
            return None, f"error: {e}"
        history, problems = validate(eng, a, b, ctx, out.get("messages"))
        if history and not problems:
            return {"a": a["id"], "b": b["id"], "messages": history, "attempts": attempt + 1}, None
        feedback = "; ".join(problems)[:1500]
    return None, feedback


def to_samples(eng, a, b, convo):
    ctx, people, hist, out = eng.chat_context(a, b), [a, b], convo["messages"], []
    for idx, (who, _, _) in enumerate(CHAT_PLAN):
        sp, ot = people[who], people[1 - who]
        side = "a" if who == 0 else "b"
        msgs = eng.twin_prompt(hist[:idx], side, sp, ot, eng.turn_goal(idx, ctx, ot))
        msgs.append({"role": "assistant", "content": hist[idx]["text"]})
        out.append({"messages": msgs})
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--personas", type=int, default=160)
    ap.add_argument("--convos", type=int, default=320)
    ap.add_argument("--workers", type=int, default=6)
    ap.add_argument("--seed", type=int, default=11)
    args = ap.parse_args()
    os.makedirs(DATA, exist_ok=True)
    kimi = Kimi()
    print(f"Teacher: {kimi.model} at {kimi.base}", flush=True)
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))
    rng = random.Random(args.seed)

    ppath = os.path.join(DATA, "personas.json")
    if os.path.exists(ppath):
        people = json.load(open(ppath))
        print(f"Reusing {len(people)} personas", flush=True)
    else:
        people = [skeleton(rng, f"syn_{i:03d}") for i in range(args.personas)]
        batches = [people[i:i + 20] for i in range(0, len(people), 20)]
        with ThreadPoolExecutor(args.workers) as ex:
            list(ex.map(lambda b: add_flavor(kimi, b), batches))
        people = [make_partial(rng, u) for u in people]
        json.dump(people, open(ppath, "w"), ensure_ascii=False, indent=1)
        print(f"Made {len(people)} personas ({sum(1 for u in people if u['prefs']['story'])} with stories)", flush=True)
    by_id = {u["id"]: u for u in people}

    pairs = [(a, b) for i, a in enumerate(people) for b in people[i + 1:] if compatible(a, b)]
    rng.shuffle(pairs)
    use, chosen = {}, []
    for a, b in pairs:
        if use.get(a["id"], 0) < 5 and use.get(b["id"], 0) < 5:
            if rng.random() < 0.5:
                a, b = b, a  # who opens the chat varies
            chosen.append((a, b))
            use[a["id"]] = use.get(a["id"], 0) + 1
            use[b["id"]] = use.get(b["id"], 0) + 1
        if len(chosen) >= args.convos:
            break

    cpath = os.path.join(DATA, "convos.jsonl")
    done = set()
    if os.path.exists(cpath):
        for line in open(cpath):
            c = json.loads(line)
            done.add((c["a"], c["b"]))
    todo = [(a, b) for a, b in chosen if (a["id"], b["id"]) not in done]
    print(f"{len(chosen)} chats planned, {len(done)} already done, {len(todo)} to generate", flush=True)
    lock, kept, dropped, t0 = threading.Lock(), 0, 0, time.time()
    with ThreadPoolExecutor(args.workers) as ex, open(cpath, "a") as fout:
        futs = {ex.submit(make_convo, kimi, eng, a, b): (a, b) for a, b in todo}
        for n, f in enumerate(as_completed(futs), 1):
            convo, why = f.result()
            with lock:
                if convo:
                    kept += 1
                    fout.write(json.dumps(convo, ensure_ascii=False) + "\n")
                    fout.flush()
                else:
                    dropped += 1
                if n % 10 == 0 or n == len(todo):
                    u = kimi.usage
                    print(f"  {n}/{len(todo)} · kept {kept} · dropped {dropped} · {u['prompt_tokens']:,} in / "
                          f"{u['completion_tokens']:,} out tokens · {time.time() - t0:.0f}s"
                          + (f" · last drop: {why[:120]}" if why and not convo else ""), flush=True)

    convos = [json.loads(line) for line in open(cpath)]
    rng2 = random.Random(5)
    rng2.shuffle(convos)
    n_valid = max(1, len(convos) // 10)
    for name, part in (("valid", convos[:n_valid]), ("train", convos[n_valid:])):
        with open(os.path.join(DATA, f"{name}.jsonl"), "w") as f:
            for c in part:
                for s in to_samples(eng, by_id[c["a"]], by_id[c["b"]], c):
                    f.write(json.dumps(s, ensure_ascii=False) + "\n")
    print(f"Done: {len(convos)} chats -> {(len(convos) - n_valid) * len(CHAT_PLAN)} train / {n_valid * len(CHAT_PLAN)} valid samples")
    print(f"Kimi usage this run: {kimi.usage}")


if __name__ == "__main__":
    main()
