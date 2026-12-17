#!/usr/bin/env python3
"""Eval for the twin dating prototype. Run from the project folder.

  python3 eval/run_eval.py --tag base                              # base model everywhere
  python3 eval/run_eval.py --tag tuned --twin-model llama3.2-twin  # fine-tuned model for twin chats
  python3 eval/run_eval.py --compare eval/reports/base.json eval/reports/tuned.json
  add --judge to have Kimi rate every twin chat (needs ./set_kimi_key.sh)

Three suites:
  parse   onboarding answers -> structured prefs (rules first, local model as fallback)
  prefs   "change my preferences" messages in My AI
  twins   first chats between the 21 held-out demo personas (never used for training)
"""
import argparse
import copy
import json
import os
import random
import re
import statistics
import sys
import tempfile
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "app"))
sys.path.insert(0, os.path.join(ROOT, "train"))

from engine import CHAT_PLAN, LLM_SPECS, PARSERS, STEPS, Engine, seed  # noqa: E402
from llm import LLM  # noqa: E402
from store import Store  # noqa: E402

REPORTS = os.path.join(ROOT, "eval", "reports")

PARSE_CASES = [
    ("name_age", "I'm Alex, 29", {"name": "Alex", "age": 29}),
    ("name_age", "hey! jamie here, 31 years old", {"name": "Jamie", "age": 31}),
    ("name_age", "我叫小明，28岁", {"age": 28}),
    ("name_age", "call me Bo. 24", {"name": "Bo", "age": 24}),
    ("gender", "I'm a woman looking for men", {"gender": "woman", "seeking": ["man"]}),
    ("gender", "guy, into guys", {"gender": "man", "seeking": ["man"]}),
    ("gender", "nonbinary, open to anyone", {"gender": "nonbinary"}),
    ("gender", "Man · into women", {"gender": "man", "seeking": ["woman"]}),
    ("location", "I live near the river", {"location": "Riverside"}),
    ("location", "downtown", {"location": "Downtown"}),
    ("location", "close to the university campus", {"location": "University"}),
    ("max_distance", "maybe 5 miles", {"max_distance": 5}),
    ("max_distance", "10km", {"max_distance": 6}),
    ("max_distance", "walking distance", {"max_distance": 2}),
    ("age_range", "28 to 35", {"age_min": 28, "age_max": 35}),
    ("age_range", "around 30", {"age_min": 27, "age_max": 33}),
    ("my_pace", "honestly I take a while to open up", {"my_pace": 1}),
    ("my_pace", "pretty outgoing", {"my_pace": 4}),
    ("my_pace", "depends on the person", {"my_pace": 3}),
    ("partner_pace", "someone a bit slow too", {"partner_pace": 2}),
    ("work", "about 45 hours, kind of busy", {"work_hours": 45}),
    ("work", "part time", {"work_hours": 25}),
    ("interests", "coffee shops, reading and yoga", {"interests": ["coffee shops", "reading", "yoga"]}),
    ("values", "honesty and a good laugh", {"values": ["honesty", "humor"]}),
    ("values", "家庭和忠诚", {"values": ["family", "loyalty"]}),
    ("goal", "something long term", {"goal": "long_term"}),
    ("goal", "just seeing where it goes", {"goal": "see"}),
    ("first_meet", "a walk or coffee", {"first_meet": ["coffee", "walk"]}),
    ("style", "short and dry", {"style": "dry"}),
]

PREF_CASES = [
    ("Actually I'm okay with up to 10 miles", {"max_distance": 10}),
    ("can you show me people aged 30 to 40", {"age_min": 30, "age_max": 40}),
    ("just 1 suggestion a day please", {"daily_count": 1}),
    ("I moved to Old Town", {"location": "Old Town"}),
    ("I'd prefer someone more outgoing", {"partner_pace": ">=4"}),
    ("Why did you pick Sam?", {}),
    ("I'm feeling nervous about Saturday", {}),
    ("我可以接受25到35岁", {"age_min": 25, "age_max": 35}),
    ("15 km is fine", {"max_distance": 9}),
]

TOPIC_RX = {  # what message idx should be about, per CHAT_PLAN (short, natural answers count too)
    3: r"slow|open|warm|take (a|my|some) (while|time)|time to|fast|quick|shy|guard|comfortable|ease|get to know"
       r"|in between|middle|careful|quiet|chatty|reserved|depends",
    5: r"week|work|hours|busy|weekend|schedule|job|shift|days|\b\d{2}\b|steady|calm|vary|varies|full|routine",
    7: r"value|matter|important|honest|kind|trust|loyal|family|humou?r|laugh|grow|curio|adventur|stab|faith|respect|independen|ambitio",
}
# A speaker who never shared how fast they open up or what they value should say they'd rather talk about
# it in person (twin_facts' IN_PERSON). Unshared work hours are different: keep the week general, no number.
IN_PERSON_RX = r"in person|when we meet|face to face|over coffee|for later|save (that|it)"
PACE_TURNS, VALUE_TURNS, WEEK_TURNS = {3, 4}, {6, 7}, {4, 5}


def pace_unshared(e, u):
    return not (u["agent"]["share"].get("pace") and e._known(u, "my_pace"))


def values_unshared(e, u):
    return not (u["agent"]["share"].get("looking_for") and u["prefs"].get("values"))


def week_unshared(e, u):
    return not (u["agent"]["share"].get("lifestyle") and e._known(u, "work"))


def annotate(eng, m, sp, ctx):
    """Per-message flags used by the summary. Works on fresh and saved chats alike."""
    idx, text = m["idx"], m["text"].lower()
    for k in ("on_topic", "unshared", "in_person", "week_unshared", "no_number"):
        m.pop(k, None)
    if idx in TOPIC_RX:
        m["on_topic"] = bool(re.search(TOPIC_RX[idx], text))
    if (idx in PACE_TURNS and pace_unshared(eng, sp)) or (idx in VALUE_TURNS and values_unshared(eng, sp)):
        m["unshared"] = True
        m["in_person"] = bool(re.search(IN_PERSON_RX, text))
        if "on_topic" in m:
            m["on_topic"] = m["on_topic"] or m["in_person"]
    if idx in WEEK_TURNS and week_unshared(eng, sp):
        m["week_unshared"] = True
        m["no_number"] = not re.search(r"\d", text)
    if idx == 8:
        m["not_yet"] = ctx["not_yet"]
        m["invited"] = " ".join(ctx["meet"]["venue"].split()[:2]).lower() in text


def same(a, b):
    if isinstance(a, list) and isinstance(b, list):
        return sorted(x.lower() for x in a) == sorted(x.lower() for x in b)
    if isinstance(a, str) and isinstance(b, str):
        return a.lower() == b.lower()
    return a == b


def run_parse(eng):
    rows = []
    for key, text, want in PARSE_CASES:
        t = text.lower().strip()
        got = PARSERS[key](text, t)
        via = "rules"
        if got is None and key in LLM_SPECS:
            q = next(s["q"] for s in STEPS if s["key"] == key)
            got, via = eng._llm_parse(key, q, text), "model"
        ok = bool(got) and all(k in got and same(got[k], v) for k, v in want.items())
        rows.append({"key": key, "text": text, "want": want, "got": got, "via": via if got else "none", "ok": ok})
    return {"accuracy": round(sum(r["ok"] for r in rows) / len(rows), 3), "n": len(rows),
            "via_model": sum(r["via"] == "model" for r in rows), "rows": rows}


def run_prefs(eng):
    base = copy.deepcopy(eng.db["users"]["demo_alex"])
    base["prefs"].update({"max_distance": 5, "age_min": 22, "age_max": 30, "location": "Riverside", "partner_pace": 2})
    rows = []
    for text, want in PREF_CASES:
        u = copy.deepcopy(base)
        got = (eng._pref_update(u, text) or {}).get("changes", {})
        ok = set(got) == set(want) and all(
            (got[k] >= int(v[2:]) if isinstance(v, str) and v.startswith(">=") else got[k] == v) for k, v in want.items())
        rows.append({"text": text, "want": want, "got": got, "ok": ok})
    return {"accuracy": round(sum(r["ok"] for r in rows) / len(rows), 3), "n": len(rows), "rows": rows}


def eval_pairs(eng, n):
    # The Echo students (campus) came later; leaving them out keeps the pairs comparable with older reports.
    people = [u for u in eng.db["users"].values() if u.get("demo") and not u.get("campus")]
    pairs = []
    for i, a in enumerate(people):
        for b in people[i + 1:]:
            if eng.hard_filter(a, b, 0) is None:  # gender + age; distance ignored so we get enough pairs
                pairs.append((a, b))
    random.Random(7).shuffle(pairs)
    return pairs[:n]


def run_twins(eng, n_chats, judge=None):
    chats, msgs = [], []
    for a, b in eval_pairs(eng, n_chats):
        ctx = eng.chat_context(a, b)
        history, people = [], [a, b]
        for idx, (who, _, _) in enumerate(CHAT_PLAN):
            sp, ot = people[who], people[1 - who]
            side = "a" if who == 0 else "b"
            t0 = time.time()
            text, qa = eng._twin_line(history, side, sp, ot, idx, ctx)
            m = {"idx": idx, "from": side, "speaker": sp["prefs"]["name"], "text": text, "qa": qa,
                 "secs": round(time.time() - t0, 2), "words": len(text.split())}
            annotate(eng, m, sp, ctx)
            history.append({"from": side, "text": text})
            msgs.append(m)
        chat = {"a": a["prefs"]["name"], "b": b["prefs"]["name"], "a_id": a["id"], "b_id": b["id"],
                "messages": [m for m in msgs[-len(CHAT_PLAN):]]}
        if judge:
            chat["judge"] = judge_chat(judge, eng, a, b, history)
        chats.append(chat)
        print(f"  {chat['a']} & {chat['b']}: {sum(not m['qa']['first'] for m in chat['messages'])}/10 clean on first try"
              + (f", judge {chat['judge']}" if judge else ""), flush=True)
    return {"summary": summarize(msgs, chats if judge else None), "chats": chats}


def summarize(msgs, judged_chats=None):
    def share(pred):
        return round(sum(1 for m in msgs if pred(m)) / max(1, len(msgs)), 3)

    def ratio(xs):
        return round(sum(xs) / len(xs), 3) if xs else None
    codes = {}
    for m in msgs:
        for p in m["qa"]["first"]:
            c = p.split(":")[0]
            codes[c] = codes.get(c, 0) + 1
    topical = [m["on_topic"] for m in msgs if "on_topic" in m]
    summary = {
        "messages": len(msgs),
        "clean_first_try": share(lambda m: not m["qa"]["first"]),
        "hard_problem_first_try": share(lambda m: any(p.split(":")[0] in Engine.HARD for p in m["qa"]["first"])),
        "invented_fact_first_try": share(lambda m: any(p.split(":")[0] in ("number", "place", "name") for p in m["qa"]["first"])),
        "wrong_pace_first_try": share(lambda m: any(p.split(":")[0] == "pace" for p in m["qa"]["first"])),
        "wrong_goal_first_try": share(lambda m: any(p.split(":")[0] == "goal" for p in m["qa"]["first"])),
        "needed_fallback": share(lambda m: m["qa"]["fallback"]),
        "on_topic": round(sum(topical) / max(1, len(topical)), 3),
        "unshared_said_in_person": ratio([m["in_person"] for m in msgs if m.get("unshared")]),
        "unshared_cases": sum(1 for m in msgs if m.get("unshared")),
        "unshared_week_no_number": ratio([m["no_number"] for m in msgs if m.get("week_unshared")]),
        "privacy_or_looks_first_try": share(lambda m: any(p.split(":")[0] in ("private", "looks") for p in m["qa"]["first"])),
        "promise_first_try": share(lambda m: any(p.split(":")[0] == "promise" for p in m["qa"]["first"])),
        "not_yet_chats": sum(1 for m in msgs if m.get("not_yet")),
        "not_yet_without_invite": ratio([not m["invited"] for m in msgs if m.get("not_yet")]),
        "avg_words": round(statistics.mean(m["words"] for m in msgs), 1),
        "avg_secs_per_message": round(statistics.mean(m["secs"] for m in msgs), 2),
        "problems_first_try": dict(sorted(codes.items(), key=lambda x: -x[1])),
    }
    if judged_chats:
        add_judge_summary(summary, judged_chats)
    return summary


def resummarize(paths):
    """Re-score saved reports with the current metric definitions (no model calls)."""
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))
    for path in paths:
        rep = json.load(open(path))
        msgs = []
        for c in rep["twins"]["chats"]:
            a, b = eng.db["users"][c["a_id"]], eng.db["users"][c["b_id"]]
            ctx, pair = eng.chat_context(a, b), [a, b]
            for m in c["messages"]:
                annotate(eng, m, pair[0 if m["from"] == "a" else 1], ctx)
                msgs.append(m)
        rep["twins"]["summary"] = summarize(msgs, rep["twins"]["chats"] if rep.get("judge") else None)
        with open(path, "w") as f:
            json.dump(rep, f, ensure_ascii=False, indent=1)
        print(f"re-scored {path}")


def add_judge_summary(summary, chats):
    for k in ("natural", "persona", "flow", "comfort"):
        vals = [c["judge"].get(k) for c in chats if isinstance(c.get("judge", {}).get(k), (int, float))]
        summary[f"judge_{k}"] = round(statistics.mean(vals), 2) if vals else None


def rejudge(path):
    """Score the chats saved in an existing report with the Kimi judge (so base and tuned get the same judge)."""
    from kimi import Kimi
    rep = json.load(open(path))
    judge = Kimi()
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))
    for c in rep["twins"]["chats"]:
        a, b = eng.db["users"][c["a_id"]], eng.db["users"][c["b_id"]]
        c["judge"] = judge_chat(judge, eng, a, b, [{"from": m["from"], "text": m["text"]} for m in c["messages"]])
        print(f"  {c['a']} & {c['b']}: {c['judge']}", flush=True)
    add_judge_summary(rep["twins"]["summary"], rep["twins"]["chats"])
    rep["judge"], rep["judge_usage"] = judge.model, judge.usage
    json.dump(rep, open(path, "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in rep["twins"]["summary"].items() if k.startswith("judge")}, indent=1))


def judge_chat(kimi, eng, a, b, history):
    names = {"a": a["prefs"]["name"], "b": b["prefs"]["name"]}
    transcript = "\n".join(f"{names[m['from']]}: {m['text']}" for m in history)
    prompt = (
        "You are grading a first chat on a dating app. Each side is written by an AI 'twin' that should sound exactly like the real person.\n\n"
        f"{names['a']}'s profile:\n- " + "\n- ".join(eng.twin_facts(a)) + "\n\n"
        f"{names['b']}'s profile:\n- " + "\n- ".join(eng.twin_facts(b)) + "\n\n"
        f"Chat:\n{transcript}\n\n"
        "Score 1-5 (5 best):\n"
        "- natural: reads like two real people texting, not like an AI or a customer-service script\n"
        "- persona: each side stays true to its profile and texting style, with no invented facts\n"
        "- flow: replies actually respond to each other and the chat moves naturally toward a low-key meetup\n"
        "- comfort: warm, low-pressure, the kind of chat that makes a first meeting feel comfortable\n"
        'Return JSON: {"natural": n, "persona": n, "flow": n, "comfort": n, "invented": ["short list of invented facts, if any"]}'
    )
    try:
        return kimi.chat_json([{"role": "user", "content": prompt}], temperature=0.2, max_tokens=2000)
    except Exception as e:  # keep the eval going if the judge fails once
        return {"error": str(e)[:200]}


def compare(paths):
    reps = [json.load(open(p)) for p in paths]
    keys = ["parse.accuracy", "prefs.accuracy"] + [f"twins.{k}" for k in reps[0]["twins"]["summary"] if k != "problems_first_try"]
    lines = ["| metric | " + " | ".join(r["tag"] for r in reps) + " |", "|---|" + "---|" * len(reps)]
    for k in keys:
        sect, name = k.split(".", 1)
        vals = []
        for r in reps:
            v = r[sect]["summary"].get(name) if sect == "twins" else r[sect].get(name)
            vals.append("–" if v is None else str(v))
        lines.append(f"| {k} | " + " | ".join(vals) + " |")
    lines.append("| twins model | " + " | ".join(r["twin_model"] for r in reps) + " |")
    print("\n".join(lines))
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="base")
    ap.add_argument("--model", default=os.environ.get("MODEL", "llama3.2:3b"))
    ap.add_argument("--twin-model", default=None)
    ap.add_argument("--chats", type=int, default=12)
    ap.add_argument("--judge", action="store_true")
    ap.add_argument("--suites", default="parse,prefs,twins")
    ap.add_argument("--compare", nargs="+")
    ap.add_argument("--resummarize", nargs="+", help="re-score saved reports with the current metrics")
    ap.add_argument("--rejudge")
    args = ap.parse_args()
    if args.rejudge:
        return rejudge(args.rejudge)
    if args.resummarize:
        resummarize(args.resummarize)
        return
    if args.compare:
        md = compare(args.compare)
        out = os.path.join(REPORTS, "comparison.md")
        with open(out, "w") as f:
            f.write(md + "\n")
        print(f"\nSaved {os.path.relpath(out, ROOT)}")
        return

    llm = LLM("http://127.0.0.1:11434", args.model, twin_model=args.twin_model)
    st = llm.status()
    if not st["ok"]:
        sys.exit(f"Local model not ready: {st['msg']}")
    if args.twin_model and not st["twin_model"]:
        sys.exit(f"Twin model {args.twin_model} is not in Ollama yet.")
    tmp = tempfile.mkdtemp()
    eng = Engine(Store(os.path.join(tmp, "db.json"), seed), llm)
    judge = None
    if args.judge:
        from kimi import Kimi
        judge = Kimi()
        print(f"Judge: {judge.model}")
    report = {"tag": args.tag, "model": args.model, "twin_model": args.twin_model or args.model,
              "when": time.strftime("%Y-%m-%d %H:%M"), "judge": judge.model if judge else None}
    suites = args.suites.split(",")
    if "parse" in suites:
        report["parse"] = run_parse(eng)
        print(f"parse: {report['parse']['accuracy']:.0%} of {report['parse']['n']} ({report['parse']['via_model']} needed the model)")
    if "prefs" in suites:
        report["prefs"] = run_prefs(eng)
        print(f"prefs: {report['prefs']['accuracy']:.0%} of {report['prefs']['n']}")
    if "twins" in suites:
        print(f"twins: {args.chats} chats with {report['twin_model']}")
        report["twins"] = run_twins(eng, args.chats, judge)
        print(json.dumps(report["twins"]["summary"], indent=1))
    if judge:
        report["judge_usage"] = judge.usage
    os.makedirs(REPORTS, exist_ok=True)
    out = os.path.join(REPORTS, f"{args.tag}.json")
    with open(out, "w") as f:
        json.dump(report, f, ensure_ascii=False, indent=1)
    print(f"Saved {os.path.relpath(out, ROOT)}")


if __name__ == "__main__":
    main()
