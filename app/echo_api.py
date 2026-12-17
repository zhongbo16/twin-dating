"""Echo (the CSC318 front end) on top of twin-dating's engine.

Echo's React app is the interface; this module translates between its profile shape and twin-dating's
users, runs the twins' background chats that pick today's matches, and returns each pick as an Echo
profile plus what the twins found.

Privacy (HANDOFF §2, CLAUDE.md "隐私与诚实"):
  - Only what Echo's setup collects, and only fields the person shares, are stored. Echo never sends
    Instagram, setup-chat words, bios or after-date notes, and nothing here accepts them.
  - Echo answers that don't mean the same thing here are left unknown, never translated into a different
    fact: "casual" isn't a goal twin-dating knows, and Echo's pace (chat first vs meet soon) is not
    twin-dating's pace (how fast someone opens up). Unknown areas score NEUTRAL, the twin says it would
    rather talk about them in person, and they become questions worth asking.
"""

from world import GENDERS, color_for

ECHO_INTERESTS = {
    "Hiking": "hiking", "Bouldering": "climbing", "Indie music": "indie music", "Indie films": "indie films",
    "Cooking": "cooking", "Coffee spots": "coffee", "Board games": "board games", "Reading": "reading",
    "Running": "running", "Museums": "museums", "Photography": "photography", "Live music": "live music",
    "Baking": "baking", "Video games": "video games", "Yoga": "yoga", "Thrifting": "thrifting",
}
# Echo value -> twin-dating value, only where they mean the same thing.
ECHO_VALUES = {"Honest communication": "honesty", "Kindness": "kindness", "Ambition": "ambition", "Family": "family",
               "Humour": "humor", "Curiosity": "curiosity", "Independence": "independence"}
VALUE_TO_ECHO = {v: k for k, v in ECHO_VALUES.items()}
ECHO_GOALS = {"long-term": "long_term", "open-to-see": "see"}  # "casual" has no equivalent: left unknown
GOAL_TO_ECHO = {"long_term": "long-term", "see": "open-to-see", "friends_first": "friends-first"}
ECHO_GENDERS = set(GENDERS)  # woman, man, nonbinary
INTEREST_TO_ECHO = {v: k for k, v in ECHO_INTERESTS.items()}

ALLOWED_FIELDS = {"name", "age", "program", "year", "interests", "values", "goal", "share", "gender", "seeking", "ageRange"}


def _shares(p, field):
    return (p.get("share") or {}).get(field) is not False


def to_twin_user(p):
    """An Echo profile as twin-dating prefs, share switches and the list of questions actually answered."""
    unknown = sorted(set(p) - ALLOWED_FIELDS)
    if unknown:
        raise ValueError(f"Echo doesn't send these fields: {', '.join(unknown)}")
    name = str(p.get("name") or "").strip()[:40]
    age = int(p.get("age") or 0)
    gender = p.get("gender")
    seeking = [g for g in (p.get("seeking") or []) if g in ECHO_GENDERS]
    lo, hi = (p.get("ageRange") or [18, 30])[:2]
    if not name or not 18 <= age <= 99 or gender not in ECHO_GENDERS or not seeking:
        raise ValueError("Echo needs a name, an age, and who you'd like to meet before your Echo can look for matches.")
    interests = [ECHO_INTERESTS[i] for i in p.get("interests") or [] if i in ECHO_INTERESTS]
    values = [ECHO_VALUES[v] for v in p.get("values") or [] if v in ECHO_VALUES]
    goal = ECHO_GOALS.get(p.get("goal"))
    year, field = str(p.get("year") or "").strip(), str(p.get("program") or "").strip()
    if year.lower().startswith("grad"):  # Echo's "Grad student" chip
        job = f"{field} grad student".strip() if field else "grad student"
    else:
        job = " ".join(x for x in (year, field, "student") if x) if (year or field) else ""
    job = job if _shares(p, "program") else ""
    prefs = {
        "name": name, "age": age, "gender": gender, "seeking": seeking, "location": "University", "max_distance": 4,
        "age_min": max(18, int(lo)), "age_max": max(int(lo), int(hi)),
        # The same values a skipped question leaves behind; they're not in `answered`, so never used as facts.
        "my_pace": 3, "partner_pace": 3, "work_hours": 40, "fast_paced": False, "goal": goal or "see",
        "interests": interests, "values": values, "first_meet": ["coffee", "walk"], "style": "warm",
        "job": job, "story": "", "about": "",
    }
    answered = ["name_age", "gender", "location", "max_distance", "age_range"]
    answered += ["interests"] if interests else []
    answered += ["values"] if values else []
    answered += ["goal"] if goal else []
    share = {"pace": False, "lifestyle": False, "neighborhood": False, "story": False,
             "interests": _shares(p, "interests"),
             # twin-dating shares goal and values together: both must be on.
             "looking_for": _shares(p, "goal") and _shares(p, "values"),
             "job": _shares(p, "program")}
    return prefs, share, answered


def save_profile(eng, uid, profile):
    """Create or update the twin-dating user behind an Echo profile. Returns the uid."""
    prefs, share, answered = to_twin_user(profile)
    with eng.s.lock:
        u = eng.db["users"].get(uid) if uid else None
        if u is None or not u.get("echo"):
            uid = eng.new_user()
            u = eng.db["users"][uid]
        u.update({"echo": True, "prefs": prefs, "agent": {"look": "A", "share": share}})
        u["onboarding"].update({"done": True, "step": 99, "answered": answered, "messages": []})
        eng.s.save()
    return uid


def person_profile(eng, other):
    """A twin-dating person as an Echo Profile, limited to what they share; unknowns stay hidden."""
    p, sh = other["prefs"], (other.get("agent") or {}).get("share", {})
    known = lambda k: eng._known(other, k)  # noqa: E731
    looking = sh.get("looking_for")
    interests = [INTEREST_TO_ECHO.get(i, i[:1].upper() + i[1:]) for i in p.get("interests", [])] if sh.get("interests") else []
    values = [VALUE_TO_ECHO.get(v, v[:1].upper() + v[1:]) for v in p.get("values", [])] if looking else []
    goal_known = bool(looking and known("goal") and p.get("goal") in GOAL_TO_ECHO)
    story = p.get("story") if p.get("story") and sh.get("story", True) and looking else ""
    job = p.get("job") if sh.get("job", True) else ""
    c1, c2 = color_for(other["id"])
    return {
        "id": other["id"], "name": p.get("name", ""), "pronouns": "", "age": p.get("age"),
        "program": job or "", "year": "", "bio": p.get("about", "") if looking else "",
        "interests": interests, "values": values,
        "goal": GOAL_TO_ECHO[p["goal"]] if goal_known else "open-to-see",
        "pace": "chat-first",  # placeholder: hidden by share.pace below, never shown or said
        "prompts": [{"q": "Something very me", "a": story}] if story else [],
        "avatar": [c1, c2],
        "share": {"interests": bool(interests), "values": bool(values), "goal": goal_known, "pace": False, "program": bool(job)},
    }


def _insight(eng, uid, tid, view):
    score, pts = view["score"], view["points"] or {}
    asks = [{"text": d.get("text", ""), "ask": d.get("ask", "")} for d in pts.get("diff", [])]
    asks += [{"text": o.get("text", ""), "ask": o.get("ask", "")} for o in pts.get("open", [])]
    if pts.get("story") and pts["story"].get("text"):
        story = pts["story"]["text"].rstrip(".")
        asks.append({"text": "A story worth asking about", "ask": f"Ask about this: {story[:1].lower() + story[1:]}."})
    t = eng.db["talks"][tid]
    return {
        "talk": tid, "score": score["total"], "why": score.get("why", []), "summary": score.get("summary", ""),
        "byModel": bool(score.get("by_model")), "asks": [a for a in asks if a["ask"] or a["text"]][:4],
        "notYet": bool(t.get("not_yet")), "topic": t.get("topic"), "unknown": score.get("unknown", []),
    }


def today(eng, uid, start=False):
    """Today's picks as Echo profiles. With `start`, the twins have their background chats first."""
    u = eng.user(uid)
    if not u.get("echo"):
        raise KeyError("Not an Echo profile")
    if start:
        eng.start_run(uid)
    with eng.s.lock:
        view = eng.today_view(uid)
        picks = []
        for card in view["cards"]:
            tv = eng.talk_view(uid, card["talk"])
            other = eng.user(tv["person"]["id"])
            picks.append({"profile": person_profile(eng, other), "insight": _insight(eng, uid, card["talk"], tv),
                          "decision": card["decision"]})
        live = view.get("live")
        return {"day": view["day"], "run": view["run"], "picks": picks, "empty": view["empty"],
                "progress": {"name": live["name"], "n": live["n"], "total": live["total"]} if live else None}


def decide(eng, uid, tid, choice):
    """Echo's "I'm interested" is twin-dating's "chat first"; "no" is Decline. Passing isn't sent (Echo keeps it
    undoable in Recently passed, and twin-dating never re-pairs anyone after a decision)."""
    mapped = {"interested": "chat", "no": "no"}.get(choice)
    if not mapped:
        raise ValueError("Unknown choice")
    return eng.decide(uid, tid, mapped)


def block(eng, uid, tid, reason=None):
    """Block, and report when there's a reason. Closed for both sides, never matched again, nobody told why."""
    eng.block(uid, tid, reason)
    return {"ok": True}


def decision(eng, uid, tid):
    with eng.s.lock:
        return eng.decision_state(uid, tid)
