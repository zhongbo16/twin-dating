"""Product logic: onboarding chat, digital-twin chats, scoring, meetups and chats.

Each user has a digital twin that texts other people's twins in the first person,
like two real people chatting for the first time. Every LLM call has a scripted
fallback, so the app still works without the model.
"""
import datetime
import difflib
import math
import random
import re
import threading
import time
import traceback
import uuid

from llm import clean_line
from world import (
    GENDERS, GOALS, INTEREST_GROUPS, MEET_STYLES, NEIGHBORHOODS, PACE_LABELS, STYLES, VALUES, VENUES,
    color_for, demo_bots, demo_protagonist, distance,
)

DB_VERSION = 6  # 6: students for Echo (world.CAMPUS_ROWS), added by _upgrade's refresh of demo people
NEUTRAL = 60          # score for an area one of the two people never answered: unknown, not good or bad
MAX_TALKS = 3          # twin chats per user per day
MIN_SCORE = 60         # below this, never suggest
GOOD_FIT = 65          # the Twins page leads with chats at or above this (or today's picks)
# Why two twins didn't chat, worded so nobody can tell who was outside whose range. Older stored reasons map here too.
AGE_REASON = "Your age ranges don't line up"
LATER_REASON = "Your twin chatted with closer fits first"
SOFT_REASONS = {"Outside your age range": AGE_REASON, "You're outside their age range": AGE_REASON,
                "Lower fit on paper, so your twin chatted with stronger fits first": LATER_REASON}
WEIGHTS = {"pace": .25, "lifestyle": .20, "values": .20, "interests": .15, "communication": .10, "logistics": .10}
TOPIC_LABELS = {
    "pace": "Pace", "lifestyle": "Weekly rhythm", "values": "Values", "interests": "Interests",
    "communication": "Communication", "logistics": "Distance",
}
ALL_GENDERS = list(GENDERS)
# After-meet check-in. "maybe" means "I need to know more", not "no": it still counts as wanting to know each other.
AGAIN = ("yes", "maybe", "no")
EXPECT = ("same", "better", "different")   # compared to what the twins' chat led you to expect
# What a twin says about a topic its person never shared: not vague filler, an honest "let's talk in person".
IN_PERSON = "If it comes up, say you'd rather talk about that in person."
# A real difference that's worth a conversation before plans. With a modest fit on paper, the twins say so
# instead of inviting: chats don't all end in a meet, and nobody is set up to expect more than is there.
SERIOUS_DIFFS = (("You open up at different speeds", "how fast we each open up"),
                 ("Different weeks", "how different our weeks are"),
                 ("Hoping for different things", "what we're each hoping for"))
# Questions a twin can't answer until its person does; each can also be kept for in person.
ASK_KEYS = {"my_pace": "how fast you open up", "work": "what your weeks look like",
            "values": "what matters most to you", "goal": "what you're hoping for"}
AREA_OF_KEY = {"my_pace": "pace", "work": "lifestyle", "values": "values", "goal": "goal"}
REPORT_REASONS = {"uncomfortable": "Made me uncomfortable", "fake": "Seems fake",
                  "personal": "Asked for money or personal details", "pressure": "Pressured me to meet or share",
                  "other": "Something else"}
REVISIT_DAYS = 7      # a twin checks back in with someone after this long, only if neither person ever decided
NOT_YET_BELOW = GOOD_FIT  # below a good fit on paper, with a real difference: talk first

# One first chat between two twins: (speaker 0 = you / 1 = them, topic scored after this message, goal)
CHAT_PLAN = [
    (0, None, "Say hi to {o} in a natural, light way and ask about something on their profile: {hook}."),
    (1, "interests", "Reply warmly, answer what they asked, share one thing you love doing, and ask them something back."),
    (0, None, "React to what they said. Share a small detail or story that's very you. Then casually ask if they open up fast or take a while with new people."),
    (1, "pace", "Answer honestly, in your own words, how fast you open up with new people. Ask what about them."),
    (0, None, "Answer honestly how fast you open up. Mention what your week usually looks like, like how busy work is."),
    (1, "lifestyle", "React, and share what your week looks like too. Then ask what matters most to them in a relationship."),
    (0, None, "Say what matters most to you in a relationship, using your values. Ask them the same."),
    (1, "values", "Answer with your own values. {hint}"),
    (0, "logistics", "{invite}"),
    (1, None, "{close}"),
]
TALK_LEN = len(CHAT_PLAN)

GENDER_CHIPS = {
    "Woman · into men": ("woman", ["man"]),
    "Woman · into women": ("woman", ["woman"]),
    "Man · into women": ("man", ["woman"]),
    "Man · into men": ("man", ["man"]),
    "Woman · into everyone": ("woman", ALL_GENDERS),
    "Man · into everyone": ("man", ALL_GENDERS),
    "Nonbinary · into everyone": ("nonbinary", ALL_GENDERS),
}
SKIP = "Skip"
STEPS = [
    {"key": "name_age", "essential": True, "q": "First, what should I call you, and how old are you?", "chips": []},
    {"key": "gender", "essential": True, "q": "Who are you, and who would you like to meet?", "chips": list(GENDER_CHIPS)},
    {"key": "location", "essential": True, "q": "Which neighborhood do you live in?", "chips": list(NEIGHBORHOODS)},
    {"key": "max_distance", "essential": True, "q": "How far would you travel for a first meet?", "chips": ["2 mi", "5 mi", "10 mi", "25 mi"]},
    {"key": "age_range", "essential": True, "q": "What age range feels right?", "chips": ["22–28", "25–32", "28–35", "32–40", "35–45"]},
    {"key": "checkpoint", "q": "That's enough for your twin to start meeting people. Want to keep going? The more I know, the more your twin sounds like you.", "chips": ["Keep going", "Start now"]},
    {"key": "interests", "q": "What do you love doing on a free afternoon?", "chips": ["Coffee & bookstores", "Hiking & outdoors", "Cooking & food", "Live music & dancing", "Museums & art", SKIP]},
    {"key": "values", "q": "What matters most to you in a relationship?", "chips": ["Honesty & kindness", "Humor & adventure", "Family & loyalty", "Growth & curiosity", SKIP]},
    {"key": "my_pace", "q": "When you meet someone new, are you a slow burn or open right away?", "chips": PACE_LABELS + [SKIP]},
    {"key": "partner_pace", "q": "And who do you click with: someone who warms up slowly, or someone open from the start?", "chips": PACE_LABELS + [SKIP]},
    {"key": "work", "q": "How many hours a week do you usually work?", "chips": ["Under 35", "35–45", "45–55", "55+", SKIP]},
    {"key": "goal", "q": "What are you hoping for right now?", "chips": list(GOALS.values()) + [SKIP]},
    {"key": "first_meet", "q": "What kind of first meet feels most comfortable?", "chips": list(MEET_STYLES.values()) + [SKIP]},
    {"key": "story", "q": "Tell me one small thing that's very you, like a habit or a recent story. Your twin will bring it up naturally.", "chips": [SKIP]},
    {"key": "style", "q": "Last one: how do you text?", "chips": [v[0] for v in STYLES.values()] + [SKIP]},
]
STEP_INDEX = {s["key"]: i for i, s in enumerate(STEPS)}
CHECKPOINT = STEP_INDEX["checkpoint"]
ESSENTIAL_KEYS = [s["key"] for s in STEPS if s.get("essential")]
DEEP_KEYS = [s["key"] for s in STEPS[CHECKPOINT + 1:]]
GREETING = "Hi! I'm going to become your digital twin, so I can chat with people for you before you meet. Tap an option or type anything. "

AI_QUICK = ["Why these picks?", "Help me prepare for my meetup", "Update my preferences", "I'm feeling nervous"]


def seed():
    users = demo_bots()
    alex = demo_protagonist()
    users[alex["id"]] = alex
    return {"version": DB_VERSION, "day_offset": 0, "users": users, "talks": {}, "runs": {},
            "decisions": {}, "chats": {}, "ai_chats": {}, "checkins": [], "reports": []}


def meet_metrics(db):
    """North star: of meets where both people checked in, the share where both still want to know each other
    (yes or maybe). Aggregate counts only; no names or individual answers."""
    latest = {}
    for c in db.get("checkins", []):
        latest[(c["talk"], c["uid"])] = c
    by_talk = {}
    for (tid, _), c in latest.items():
        by_talk.setdefault(tid, []).append(c)
    pairs = [cs for cs in by_talk.values() if len(cs) == 2]
    keen = lambda c: c["again"] in ("yes", "maybe")  # noqa: E731
    pct = lambda n, d: round(100 * n / d, 1) if d else None  # noqa: E731
    rated = [c for c in latest.values() if c.get("expect")]
    return {
        "checkins": len(latest),
        "pairs_both_checked_in": len(pairs),
        "north_star_pct": pct(sum(all(map(keen, cs)) for cs in pairs), len(pairs)),
        "both_yes_pct": pct(sum(all(c["again"] == "yes" for c in cs) for cs in pairs), len(pairs)),
        "again": {k: sum(c["again"] == k for c in latest.values()) for k in AGAIN},
        "expect": {k: sum(c.get("expect") == k for c in rated) for k in EXPECT},
        "felt_different_pct": pct(sum(c["expect"] == "different" for c in rated), len(rated)),
    }


def clamp(v, lo=0, hi=100):
    return max(lo, min(hi, int(round(v))))


def now():
    return time.time()


def is_skip(t):
    return t.strip() in ("skip", "pass", "next", "later", "跳过", "不想说", "下一个")


# ---------------------------------------------------------------- answer parsing
W_RX = r"\b(woman|women|female|females|girl|girls|lady|ladies)\b|女"
M_RX = r"\b(man|men|male|males|guy|guys|boy|boys)\b|男"
N_RX = r"\b(non-?binary|enby|genderqueer)\b"
ALL_RX = r"\b(everyone|anyone|all|both|any gender|whoever)\b|都"


def _genders_in(s):
    out = []
    if re.search(W_RX, s):
        out.append("woman")
    if re.search(M_RX, s):
        out.append("man")
    if re.search(N_RX, s):
        out.append("nonbinary")
    return out


def parse_name_age(text, t):
    m = re.search(r"(?<!\d)(1[89]|[2-9]\d)(?!\d)", text)
    if not m:
        return None
    age = int(m.group(1))
    rest = text[: m.start()] + " " + text[m.end():]
    rest = re.sub(r"(?i)\b(hi|hello|hey|i'm|i am|im|my name is|my name's|name's|name is|call me|it's|its|and|years?|old|yo|y/o|age|aged|turning|just|i|am|me|here)\b", " ", rest)
    rest = re.sub(r"我叫|我是|叫我|岁|今年|名字", " ", rest)
    words = re.findall(r"[^\W\d_][\w'-]*", rest)
    if not words:
        return None
    name = words[0][0].upper() + words[0][1:]
    return {"name": name[:24], "age": age}


def parse_gender(text, t):
    for chip, (g, s) in GENDER_CHIPS.items():
        if t == chip.lower():
            return {"gender": g, "seeking": list(s)}
    m = re.search(r"(looking for|into|seeking|interested in|attracted to|want to meet|\blike\b|\bdate\b|dating|喜欢|想找|找)", t)
    if not m:
        return None
    me, want = _genders_in(t[: m.start()]), _genders_in(t[m.end():])
    if re.search(ALL_RX, t[m.end():]):
        want = list(ALL_GENDERS)
    if len(me) == 1 and want:
        return {"gender": me[0], "seeking": want}
    return None


def parse_location(text, t):
    for n in NEIGHBORHOODS:
        if n.lower() in t:
            return {"location": n}
    aliases = {"downtown": "Downtown", "center": "Downtown", "central": "Downtown", "campus": "University",
               "suburb": "South Suburbs", "south": "South Suburbs", "north": "Northgate", "east": "Eastside",
               "west": "Westpark", "river": "Riverside", "hill": "Hillcrest", "port": "Harbor", "old": "Old Town"}
    for k, v in aliases.items():
        if re.search(r"\b" + k, t):
            return {"location": v}
    return None


def parse_distance(text, t):
    m = re.search(r"(\d+(?:\.\d+)?)", t)
    if not m:
        if re.search(r"walk", t):
            return {"max_distance": 2}
        if re.search(r"anywhere|any distance|don't mind|whatever|随便", t):
            return {"max_distance": 30}
        return None
    v = float(m.group(1))
    if "km" in t or "公里" in t:
        v *= 0.62
    return {"max_distance": max(1, min(50, round(v)))}


def parse_age_range(text, t):
    nums = [int(x) for x in re.findall(r"(?<!\d)(\d{2})(?!\d)", t) if 18 <= int(x) <= 99]
    if len(nums) >= 2:
        lo, hi = sorted(nums[:2])
    elif len(nums) == 1:
        lo, hi = nums[0] - 3, nums[0] + 3
    else:
        return None
    lo = max(18, lo)
    return {"age_min": lo, "age_max": max(lo + 1, hi)}


def parse_pace_value(t):
    for i, label in enumerate(PACE_LABELS):
        if t == label.lower():
            return i + 1
    if re.search(r"in between|in the middle|middle|depends|both|mix|average|somewhere|中间", t):
        return 3
    slow = re.search(r"slow|shy|reserved|take (my|some|a while|time)|takes? (a )?while|introvert|careful|quiet|warm up|open up|burn|慢|内向", t)
    fast = re.search(r"\bopen\b(?!\s+up)|outgoing|extrovert|fast|quick|right away|immediately|social|开放|外向", t)
    mild = re.search(r"a bit|a little|somewhat|kind of|kinda|fairly|pretty|quite|有点|比较", t)
    if slow and not fast:
        return 2 if mild else 1
    if fast and not slow:
        return 4 if mild else 5
    return None


WORK_CHIPS = {"under 35": 32, "35–45": 40, "45–55": 50, "55+": 60}


def parse_work(text, t):
    if t in WORK_CHIPS:
        h = WORK_CHIPS[t]
    else:
        m = re.search(r"(?<!\d)(\d{1,3})(?:\s*(?:-|–|to)\s*(\d{1,3}))?(?!\d)", t)
        if m:
            h = (int(m.group(1)) + int(m.group(2) or m.group(1))) / 2
        elif "part" in t:
            h = 25
        elif "full" in t:
            h = 40
        elif "student" in t:
            h = 25
        elif re.search(r"not working|unemployed|retired|between jobs", t):
            h = 10
        else:
            return None
    h = max(0, min(100, round(h)))
    fast = h >= 50 or bool(re.search(r"fast|busy|hectic|crazy|快|忙", t) and not re.search(r"not (that )?(fast|busy)", t))
    return {"work_hours": h, "fast_paced": fast}


def parse_interests(text, t):
    t2 = re.sub(r"\b(i (really )?(like|love|enjoy)|my hobbies are|hobbies|usually|mostly|on weekends|i'm into|love|like)\b", " ", t)
    parts = [p.strip(" .!-:") for p in re.split(r",|;|&|/|\band\b|\bor\b|、|，|和|\+", t2)]
    parts = [p for p in parts if 1 < len(p) <= 32]
    return {"interests": parts[:6]} if parts else None


VALUE_KEYS = {
    "honesty": r"hones|truth|trust|诚实|真诚", "kindness": r"kind|caring|gentle|善良|温柔", "humor": r"humou?r|funny|laugh|幽默",
    "loyalty": r"loyal|commit|忠诚", "family": r"family|家庭|家人", "growth": r"grow|learn|improv|成长",
    "adventure": r"adventur|travel|explor|冒险", "stability": r"stab|secur|steady|稳定", "curiosity": r"curio|好奇",
    "ambition": r"ambiti|driven|career|上进", "independence": r"independ|space|freedom|独立", "faith": r"faith|relig|church|god|信仰",
}


def parse_values(text, t):
    vals = [k for k, rx in VALUE_KEYS.items() if re.search(rx, t)]
    return {"values": vals[:4]} if vals else None


MEET_KEYS = {
    "coffee": r"coffee|caf|tea|咖啡|茶",
    "walk": r"walk|park|hike|stroll|outdoor|散步|公园",
    "culture": r"book|museum|gallery|art|exhibit|书|博物馆|展",
    "activity": r"activity|climb|class|game|bowling|sport|pottery|运动|活动",
    "food": r"market|food|dinner|lunch|brunch|eat|drink|bar|吃|饭",
}


def parse_first_meet(text, t):
    styles = [k for k, rx in MEET_KEYS.items() if re.search(rx, t)]
    return {"first_meet": styles} if styles else None


def parse_goal(text, t):
    if re.search(r"friend|朋友", t):
        return {"goal": "friends_first"}
    if re.search(r"see where|casual|not sure|unsure|explor|随缘|看看", t):
        return {"goal": "see"}
    if re.search(r"long|serious|relationship|partner|marri|settle|长期|认真|结婚", t):
        return {"goal": "long_term"}
    return None


def parse_story(text, t):
    return {"story": text.strip()[:240]} if len(text.strip()) > 3 else None


def parse_style(text, t):
    for k, (label, _) in STYLES.items():
        if t == label.lower():
            return {"style": k}
    if re.search(r"short|dry|brief|lowercase|简短|冷", t):
        return {"style": "dry"}
    if re.search(r"energ|excit|emoji|!|热情", t):
        return {"style": "energetic"}
    if re.search(r"long|thought|deep|paragraph|认真|长", t):
        return {"style": "thoughtful"}
    return {"style": "warm"}


PARSERS = {
    "name_age": parse_name_age, "gender": parse_gender, "location": parse_location,
    "max_distance": parse_distance, "age_range": parse_age_range,
    "my_pace": lambda x, t: (lambda v: {"my_pace": v} if v else None)(parse_pace_value(t)),
    "partner_pace": lambda x, t: (lambda v: {"partner_pace": v} if v else None)(parse_pace_value(t)),
    "work": parse_work, "interests": parse_interests, "values": parse_values, "first_meet": parse_first_meet,
    "goal": parse_goal, "story": parse_story, "style": parse_style,
}

_g_enum = {"type": "string", "enum": ALL_GENDERS + ["unknown"]}
LLM_SPECS = {
    "name_age": ({"type": "object", "properties": {"name": {"type": "string"}, "age": {"type": "integer"}}, "required": ["name", "age"]},
                 "Return the person's first name and age in years. Use \"unknown\" and 0 if not given."),
    "gender": ({"type": "object", "properties": {"gender": _g_enum, "seeking": {"type": "array", "items": {"type": "string", "enum": ALL_GENDERS}}}, "required": ["gender", "seeking"]},
               "Return the person's own gender and the genders they want to date."),
    "location": ({"type": "object", "properties": {"neighborhood": {"type": "string", "enum": list(NEIGHBORHOODS) + ["unknown"]}}, "required": ["neighborhood"]},
                 "Which listed neighborhood is the person based in?"),
    "max_distance": ({"type": "object", "properties": {"miles": {"type": "number"}}, "required": ["miles"]},
                     "How many miles would they travel? Return 0 if not said."),
    "age_range": ({"type": "object", "properties": {"min": {"type": "integer"}, "max": {"type": "integer"}}, "required": ["min", "max"]},
                  "Return the youngest and oldest partner age they want. 0 if not said."),
    "my_pace": ({"type": "object", "properties": {"pace": {"type": "integer", "enum": [0, 1, 2, 3, 4, 5]}}, "required": ["pace"]},
                "Rate 1 (slow to warm up) to 5 (open right away). 0 if unclear."),
    "partner_pace": ({"type": "object", "properties": {"pace": {"type": "integer", "enum": [0, 1, 2, 3, 4, 5]}}, "required": ["pace"]},
                     "Rate the partner they want, 1 (slow to warm up) to 5 (open right away). 0 if unclear."),
    "work": ({"type": "object", "properties": {"hours": {"type": "integer"}}, "required": ["hours"]},
             "Hours worked per week. 0 if not said."),
    "interests": ({"type": "object", "properties": {"interests": {"type": "array", "items": {"type": "string"}}}, "required": ["interests"]},
                  "List their hobbies or interests as short phrases."),
    "values": ({"type": "object", "properties": {"values": {"type": "array", "items": {"type": "string", "enum": VALUES}}}, "required": ["values"]},
               "Which of these values matter most to them in a relationship?"),
    "first_meet": ({"type": "object", "properties": {"styles": {"type": "array", "items": {"type": "string", "enum": list(MEET_STYLES)}}}, "required": ["styles"]},
                   "Which first-meet styles do they like? coffee, walk, culture (bookstore/museum), activity, food."),
    "goal": ({"type": "object", "properties": {"goal": {"type": "string", "enum": list(GOALS) + ["unknown"]}}, "required": ["goal"]},
             "What are they hoping for? long_term, see (see where it goes) or friends_first."),
}


def validate_llm(key, out, text):
    try:
        if key == "name_age":
            name, age = str(out.get("name", "")).strip(), int(out.get("age", 0))
            has_num = re.search(r"\d|twent|thirt|fort|fift|sixt|十", text.lower())
            if name and name.lower() != "unknown" and name.lower() in text.lower() and 18 <= age <= 99 and has_num:
                return {"name": name[:24], "age": age}
        elif key == "gender":
            g, s = out.get("gender"), [x for x in out.get("seeking", []) if x in GENDERS]
            if g in GENDERS and s:
                return {"gender": g, "seeking": s}
        elif key == "location":
            if out.get("neighborhood") in NEIGHBORHOODS:
                return {"location": out["neighborhood"]}
        elif key == "max_distance":
            v = float(out.get("miles", 0))
            if 0 < v <= 100:
                return {"max_distance": max(1, min(50, round(v)))}
        elif key == "age_range":
            lo, hi = int(out.get("min", 0)), int(out.get("max", 0))
            if 18 <= lo < hi <= 99:
                return {"age_min": lo, "age_max": hi}
        elif key in ("my_pace", "partner_pace"):
            v = int(out.get("pace", 0))
            if 1 <= v <= 5:
                return {key: v}
        elif key == "work":
            h = int(out.get("hours", 0))
            if 0 < h <= 100:
                return {"work_hours": h, "fast_paced": h >= 50}
        elif key == "interests":
            items = [str(x).strip().lower()[:32] for x in out.get("interests", []) if str(x).strip()]
            if items:
                return {"interests": items[:6]}
        elif key == "values":
            v = [x for x in out.get("values", []) if x in VALUES]
            if v:
                return {"values": v[:4]}
        elif key == "first_meet":
            s = [x for x in out.get("styles", []) if x in MEET_STYLES]
            if s:
                return {"first_meet": s}
        elif key == "goal":
            if out.get("goal") in GOALS:
                return {"goal": out["goal"]}
    except (TypeError, ValueError):
        return None
    return None


def learned_list(p):
    out = []
    if p.get("name"):
        out.append(["Name", f"{p['name']}, {p.get('age', '?')}"])
    if p.get("gender"):
        out.append(["Looking for", f"{GENDERS[p['gender']]} → {', '.join(GENDERS[g] for g in p.get('seeking', []))}"])
    if p.get("location"):
        out.append(["Lives in", p["location"]])
    if p.get("max_distance"):
        out.append(["Travels up to", f"{p['max_distance']} mi"])
    if p.get("age_min"):
        out.append(["Age range", f"{p['age_min']}–{p['age_max']}"])
    if p.get("interests"):
        out.append(["Loves", ", ".join(p["interests"])])
    if p.get("values"):
        out.append(["Values", ", ".join(p["values"])])
    if p.get("my_pace"):
        out.append(["Pace", PACE_LABELS[p["my_pace"] - 1]])
    if p.get("partner_pace"):
        out.append(["Clicks with", PACE_LABELS[p["partner_pace"] - 1].lower()])
    if p.get("work_hours") is not None:
        out.append(["Work", f"~{p['work_hours']} hrs/week"])
    if p.get("goal"):
        out.append(["Hoping for", GOALS[p["goal"]]])
    if p.get("first_meet"):
        out.append(["First meet", ", ".join(MEET_STYLES[s] for s in p["first_meet"])])
    if p.get("story"):
        out.append(["Very you", p["story"]])
    if p.get("style"):
        out.append(["Texts like", STYLES[p["style"]][0]])
    return out


# ---------------------------------------------------------------- scoring helpers
def _words(phrase):
    return {w for w in re.findall(r"[a-z]{3,}", phrase.lower()) if w not in {"the", "and", "with", "going", "out", "new"}}


def _groups(phrases):
    gs = set()
    for ph in phrases:
        for g, keys in INTEREST_GROUPS.items():
            if any(k in ph.lower() for k in keys):
                gs.add(g)
    return gs


def interest_overlap(a, b):
    shared = []
    for pa in a:
        wa = {w.rstrip("s") for w in _words(pa)}
        for pb in b:
            if wa & {w.rstrip("s") for w in _words(pb)}:
                shared.append(pa)
                break
    ga, gb = _groups(a), _groups(b)
    g_ratio = len(ga & gb) / max(1, len(ga | gb))
    return clamp(35 + min(2, len(shared)) * 17 + 31 * g_ratio), shared, sorted(ga & gb)


def goal_fit(a, b):
    if a == b:
        return 92
    pair = {a, b}
    if pair == {"long_term", "friends_first"}:
        return 72
    if pair == {"see", "friends_first"}:
        return 66
    return 58


class Engine:
    def __init__(self, store, llm):
        self.s = store
        self.llm = llm
        self.jobs = {}
        self._upgrade()
        self._recover()

    def _recover(self):
        """A restart kills running matching threads: drop half-finished chats so Today re-runs cleanly."""
        with self.s.lock:
            dead = [tid for tid, t in self.db["talks"].items() if t["status"] == "live"]
            for tid in dead:
                del self.db["talks"][tid]
            for runs in self.db["runs"].values():
                for run in runs.values():
                    if run["status"] == "running":
                        run["status"] = "error"
                    run["talks"] = [x for x in run["talks"] if x not in dead]
            self.s.save()

    def _upgrade(self):
        """Bring an older db up to date: refresh demo people, add the demo protagonist."""
        with self.s.lock:
            db = self.db
            if db.get("version", 1) >= DB_VERSION:
                return
            old_version = db.get("version", 1)
            for uid, bot in demo_bots().items():
                db["users"][uid] = bot
            db["users"].setdefault("demo_alex", demo_protagonist())
            db.setdefault("reports", [])
            if old_version < 5:  # new sharing switches (job, story); existing twins keep sharing what they shared before
                for u in db["users"].values():
                    if u.get("agent"):
                        u["agent"].setdefault("share", {})
                        u["agent"]["share"].setdefault("job", True)
                        u["agent"]["share"].setdefault("story", True)
            if old_version < 4:  # twins no longer accept invites for their person: redo today's undecided chats
                today = self.day()
                for tid, t in list(db["talks"].items()):
                    if t["day"] == today and tid not in db["decisions"]:
                        del db["talks"][tid]
                for runs in db["runs"].values():
                    runs.pop(today, None)
            if old_version < 3:  # unknown answers are no longer scored as defaults: refresh Alex and redo today's chats
                fresh, alex = demo_protagonist(), db["users"]["demo_alex"]
                alex["prefs"], alex["onboarding"] = fresh["prefs"], fresh["onboarding"]
                today = self.day()
                for tid, t in list(db["talks"].items()):
                    if t["day"] == today and tid not in db["decisions"]:
                        del db["talks"][tid]
                for runs in db["runs"].values():
                    runs.pop(today, None)
            field_of = {"interests": "interests", "values": "values", "my_pace": "my_pace", "partner_pace": "partner_pace",
                        "work": "work_hours", "goal": "goal", "first_meet": "first_meet", "story": "story", "style": "style"}
            for u in db["users"].values():
                if u.get("bot") or u["id"] == "demo_alex":
                    continue
                ob = u.setdefault("onboarding", {"step": 0, "done": False, "messages": []})
                p = u.get("prefs", {})
                ob["answered"] = [k for k in ESSENTIAL_KEYS if ob.get("done")] + [k for k, f in field_of.items() if p.get(f)]
                if ob.get("done"):
                    nxt = next((i for i, s in enumerate(STEPS) if i > CHECKPOINT and s["key"] not in ob["answered"]), len(STEPS))
                    ob["step"] = nxt
                if u.get("agent"):
                    u["agent"].setdefault("share", {})
            db["version"] = DB_VERSION
            self.s.save()

    # ------------------------------------------------------------ basics
    @property
    def db(self):
        return self.s.db

    def day(self):
        return (datetime.date.today() + datetime.timedelta(days=self.db.get("day_offset", 0))).isoformat()

    def day_label(self):
        d = datetime.date.fromisoformat(self.day())
        return d.strftime("%A, %b ") + str(d.day)

    def user(self, uid):
        u = self.db["users"].get(uid)
        if not u:
            raise KeyError("Unknown user")
        return u

    @staticmethod
    def ready(u):
        return bool(u.get("onboarding", {}).get("done") and u.get("agent"))

    def new_user(self):
        uid = "u_" + uuid.uuid4().hex[:8]
        with self.s.lock:
            self.db["users"][uid] = {
                "id": uid, "bot": False, "created": now(), "prefs": {}, "agent": None,
                "onboarding": {"step": 0, "done": False, "answered": [],
                               "messages": [{"from": "ai", "text": GREETING + STEPS[0]["q"]}]},
                "settings": {"daily_count": 2, "paused": False}, "learned": [],
            }
            self.s.save()
        return uid

    def real_users(self):
        return [{"id": u["id"], "name": u["prefs"].get("name") or "(not finished)", "ready": self.ready(u),
                 "demo": u.get("demo", False), "color": color_for(u["id"])}
                for u in self.db["users"].values() if not u.get("bot")]

    def other_of(self, t, uid):
        return t["b"] if t["a"] == uid else t["a"]

    def completeness(self, u):
        ob = u.get("onboarding", {})
        ans = set(ob.get("answered", []))
        if "all" in ans:
            return 100
        ess = sum(1 for k in ESSENTIAL_KEYS if k in ans)
        deep = sum(1 for k in DEEP_KEYS if k in ans)
        return round(ess * 8 + deep * 60 / len(DEEP_KEYS))

    def me_view(self, uid):
        u = self.user(uid)
        ob = u["onboarding"]
        return {"id": uid, "prefs": u["prefs"], "agent": u.get("agent"), "settings": u["settings"],
                "learned": u.get("learned", []), "onboarded": ob["done"], "color": color_for(uid),
                "completeness": self.completeness(u), "more_questions": ob.get("step", 0) < len(STEPS) or bool(self._gaps(u)),
                "demo": u.get("demo", False)}

    # ------------------------------------------------------------ onboarding (essentials first, the rest over time)
    def onboard_view(self, uid):
        u = self.user(uid)
        ob = u["onboarding"]
        step = ob["step"]
        finished = step >= len(STEPS)
        label_of = {"name_age": "Name", "gender": "Looking for", "location": "Lives in", "max_distance": "Travels up to",
                    "age_range": "Age range", "interests": "Loves", "values": "Values", "my_pace": "Pace",
                    "partner_pace": "Clicks with", "work": "Work", "goal": "Hoping for", "first_meet": "First meet",
                    "story": "Very you", "style": "Texts like"}
        answered = set(ob.get("answered", []))
        shown = {label_of[k] for k in answered if k in label_of}
        learned = [row for row in learned_list(u["prefs"]) if "all" in answered or row[0] in shown]  # never show defaults as "known"
        return {
            "messages": ob["messages"],
            "step": min(step, len(STEPS)),
            "checkpoint": CHECKPOINT,
            "chips": [] if finished else STEPS[step]["chips"],
            "learned": learned,
            "done": ob["done"], "finished": finished, "more": bool(self._gaps(u)),
            "completeness": self.completeness(u),
            "has_twin": bool(u.get("agent")),
        }

    @staticmethod
    def _gaps(u):
        ans = set(u.get("onboarding", {}).get("answered", []))
        return [] if "all" in ans else [k for k in DEEP_KEYS if k not in ans]

    def onboard_resume(self, uid, key=None):
        """Coming back later to teach the twin more: skip the checkpoint and ask the next question,
        or the one question `key` (from a topic the twin couldn't answer in a chat)."""
        u = self.user(uid)
        ob = u["onboarding"]
        with self.s.lock:
            if ob["done"] and key in ASK_KEYS and not self._known(u, key):
                ob["step"], ob["revisit"] = STEP_INDEX[key], True
                q = STEPS[ob["step"]]["q"]
                if not ob["messages"] or q not in ob["messages"][-1]["text"]:  # don't ask the same question twice in a row
                    ob["messages"].append({"from": "ai", "text": "This came up in today's chats. " + q})
                self.s.save()
                return self.onboard_view(uid)
            if ob["done"] and ob["step"] == CHECKPOINT:
                ob["step"] += 1
            gaps = self._gaps(u)
            if ob["step"] >= len(STEPS) and gaps:  # finished once, but skipped some: go back to those
                ob["step"], ob["revisit"] = STEP_INDEX[gaps[0]], True
            if ob["step"] < len(STEPS):
                q = STEPS[ob["step"]]["q"]
                if not ob["messages"] or ob["messages"][-1]["text"].find(q) < 0:
                    ob["messages"].append({"from": "ai", "text": "Welcome back. " + q})
            self.s.save()
        return self.onboard_view(uid)

    def onboard_answer(self, uid, text, chip=False):
        text = (text or "").strip()[:500]
        u = self.user(uid)
        ob = u["onboarding"]
        step = ob["step"]
        if step >= len(STEPS) or not text:
            return self.onboard_view(uid)
        st = STEPS[step]
        key, q = st["key"], st["q"]
        t = text.lower().strip()
        with self.s.lock:
            ob["messages"].append({"from": "user", "text": text})
            self.s.save()

        if key == "checkpoint":
            start_now = re.search(r"start|now|later|enough|no\b|nope|开始|以后", t) and not re.search(r"keep|continue|go on|more|yes|sure|继续", t)
            with self.s.lock:
                ob["step"] = step + 1
                if start_now:
                    reply = "Perfect. Your twin can start now. You can teach it more anytime from Me."
                else:
                    reply = "Great. " + STEPS[step + 1]["q"]
                ob["messages"].append({"from": "ai", "text": reply})
                self.s.save()
            return self.onboard_view(uid) | {"start_now": bool(start_now)}

        if not st.get("essential") and is_skip(t):
            result, skipped = {}, True
        else:
            skipped = False
            result = PARSERS[key](text, t)
            if result is None and not chip and key in LLM_SPECS:
                result = self._llm_parse(key, q, text)

        if result is None:
            reply = self._reask(q, text, st["chips"])
            with self.s.lock:
                ob["messages"].append({"from": "ai", "text": reply})
                self.s.save()
            return self.onboard_view(uid)

        with self.s.lock:
            u["prefs"].update(result)
            if not skipped and key not in ob["answered"]:
                ob["answered"].append(key)
            ob["step"] = step + 1
            while ob.get("revisit") and ob["step"] < len(STEPS) and STEPS[ob["step"]]["key"] in ob["answered"]:
                ob["step"] += 1  # second pass: only the questions still unanswered
            if ob["step"] >= CHECKPOINT and not ob["done"]:
                self._finish_prefs(u)
                ob["done"] = True
        nxt = ob["step"]
        if nxt >= len(STEPS):
            reply = f"That's everything, {u['prefs'].get('name', '')}. Your twin knows you well now."
        elif skipped:
            reply = "No problem. " + STEPS[nxt]["q"]
        else:
            reply = self._ack_for(key, result, q, text) + " " + STEPS[nxt]["q"]
        with self.s.lock:
            ob["messages"].append({"from": "ai", "text": reply})
            self.s.save()
        return self.onboard_view(uid)

    def _llm_parse(self, key, q, text):
        schema, instr = LLM_SPECS[key]
        msgs = [
            {"role": "system", "content": "You turn a person's chat reply into structured data for a dating app. Use only what the reply says. If it doesn't say, use \"unknown\" or 0. Never guess."},
            {"role": "user", "content": f"Question: {q}\nReply: {text}\n\n{instr}"},
        ]
        out = self.llm.json(msgs, schema, label="Reading your answer")
        return validate_llm(key, out, text) if isinstance(out, dict) else None

    def _ack_for(self, key, r, q, text):
        """Fixed acknowledgments for facts; the model only reacts to personal answers."""
        fixed = {
            "name_age": lambda: f"Nice to meet you, {r['name']}.",
            "gender": lambda: "Got it.",
            "location": lambda: f"{r['location']}, lovely.",
            "max_distance": lambda: f"Up to {r['max_distance']} miles, noted.",
            "age_range": lambda: f"{r['age_min']} to {r['age_max']}, got it.",
            "my_pace": lambda: "That helps a lot.",
            "partner_pace": lambda: "Good to know.",
            "work": lambda: f"About {r['work_hours']} hours, noted.",
            "goal": lambda: "Thanks for being honest.",
            "first_meet": lambda: "Nice, that's easy to plan.",
            "style": lambda: "Perfect, your twin will text like you.",
        }
        return fixed[key]() if key in fixed else self._ack(q, text)

    def _ack(self, q, text):
        out = self.llm.chat([
            {"role": "system", "content": "You are a warm, concise assistant getting to know someone so you can become their digital twin on a dating app. Reply in the same language the person writes in."},
            {"role": "user", "content": (
                f"You asked: \"{q}\"\nThey answered: \"{text}\"\n"
                "Write ONE short, natural acknowledgment of their answer, max 10 words. Examples: "
                "\"Got it, Riverside.\" / \"Nice, coffee is an easy first meet.\" / \"Love that.\"\n"
                "Do not guess their feelings, do not add facts, do not ask a question, no emojis.")},
        ], label="Writing a reply", temperature=0.5, max_tokens=30)
        out = clean_line(out or "", 90)
        if not out or "?" in out:
            out = random.choice(["Got it.", "Thanks, noted.", "Good to know.", "Love that."])
        return out

    def _reask(self, q, text, chips):
        hint = " Or tap an option below." if chips else ""
        out = self.llm.chat([
            {"role": "system", "content": "You are a warm, concise assistant getting to know someone so you can become their digital twin on a dating app. Reply in the same language the person writes in. No emojis."},
            {"role": "user", "content": f"You asked: \"{q}\"\nThey replied: \"{text}\"\nThat didn't clearly answer. In 1–2 short sentences: if they asked something, answer it briefly; then kindly ask the question again."},
        ], label="Writing a reply", temperature=0.6, max_tokens=90)
        out = clean_line(out or "", 260)
        return (out or f"Sorry, I didn't quite catch that. {q}") + hint

    def _finish_prefs(self, u):
        p = u["prefs"]
        p.setdefault("max_distance", 10)
        p.setdefault("age_min", max(18, p.get("age", 30) - 4))
        p.setdefault("age_max", p.get("age", 30) + 4)
        p.setdefault("my_pace", 3)
        p.setdefault("partner_pace", 3)
        p.setdefault("work_hours", 40)
        p.setdefault("fast_paced", p["work_hours"] >= 50)
        p.setdefault("interests", [])
        p.setdefault("values", [])
        p.setdefault("first_meet", ["coffee"])
        p.setdefault("goal", "see")
        p.setdefault("story", "")
        p.setdefault("style", "warm")
        p.setdefault("about", "")
        p.setdefault("location", "Downtown")
        p.setdefault("gender", "woman")
        p.setdefault("seeking", ["man"])

    # ------------------------------------------------------------ prefs / twin / settings
    def save_prefs(self, uid, data):
        u = self.user(uid)
        p = dict(u["prefs"])
        try:
            p["name"] = str(data.get("name", p.get("name", ""))).strip()[:24] or p.get("name", "")
            p["age"] = max(18, min(99, int(data.get("age", p.get("age", 30)))))
            if data.get("gender") in GENDERS:
                p["gender"] = data["gender"]
            seeking = [g for g in data.get("seeking", []) if g in GENDERS]
            if seeking:
                p["seeking"] = seeking
            if data.get("location") in NEIGHBORHOODS:
                p["location"] = data["location"]
            p["max_distance"] = max(1, min(50, int(float(data.get("max_distance", p.get("max_distance", 10))))))
            lo, hi = int(data.get("age_min", p.get("age_min", 25))), int(data.get("age_max", p.get("age_max", 35)))
            p["age_min"], p["age_max"] = max(18, min(lo, hi)), max(19, max(lo, hi))
            p["my_pace"] = max(1, min(5, int(data.get("my_pace", p.get("my_pace", 3)))))
            p["partner_pace"] = max(1, min(5, int(data.get("partner_pace", p.get("partner_pace", 3)))))
            p["work_hours"] = max(0, min(100, int(float(data.get("work_hours", p.get("work_hours", 40))))))
            p["fast_paced"] = p["work_hours"] >= 50
            if "interests" in data:
                raw = data["interests"]
                items = raw if isinstance(raw, list) else re.split(r",|;", str(raw))
                p["interests"] = [s.strip().lower()[:32] for s in items if s.strip()][:6]
            if "values" in data:
                p["values"] = [v for v in data["values"] if v in VALUES][:4]
            fm = [s for s in data.get("first_meet", []) if s in MEET_STYLES]
            if fm:
                p["first_meet"] = fm
            if data.get("goal") in GOALS:
                p["goal"] = data["goal"]
            if data.get("style") in STYLES:
                p["style"] = data["style"]
            if "story" in data:
                p["story"] = str(data["story"]).strip()[:240]
        except (TypeError, ValueError) as e:
            raise ValueError(f"Some fields look wrong: {e}")
        with self.s.lock:
            u["prefs"] = p
            ob = u["onboarding"]
            if not ob["done"]:
                self._finish_prefs(u)
                ob["done"] = True
                ob["step"] = max(ob["step"], CHECKPOINT + 1)
            for k, field in (("interests", "interests"), ("values", "values"), ("story", "story")):
                if p.get(field) and k not in ob["answered"]:
                    ob["answered"].append(k)
            for k in ESSENTIAL_KEYS:
                if k not in ob["answered"]:
                    ob["answered"].append(k)
            self.s.save()
        return p

    def save_agent(self, uid, data):
        u = self.user(uid)
        share_keys = ["pace", "lifestyle", "interests", "looking_for", "neighborhood", "job", "story"]
        agent = {
            "look": data.get("look") if data.get("look") in ("A", "B", "C") else "A",
            "share": {k: bool((data.get("share") or {}).get(k, True)) for k in share_keys},
        }
        with self.s.lock:
            u["agent"] = agent
            self.s.save()
        return agent

    def save_settings(self, uid, data):
        u = self.user(uid)
        with self.s.lock:
            if data.get("daily_count") in (1, 2):
                u["settings"]["daily_count"] = data["daily_count"]
            if "paused" in data:
                u["settings"]["paused"] = bool(data["paused"])
            self.s.save()
        return u["settings"]

    def next_day(self):
        with self.s.lock:
            self.db["day_offset"] = self.db.get("day_offset", 0) + 1
            self.s.save()

    def reset(self):
        self.jobs.clear()
        self.s.reset()

    # ------------------------------------------------------------ people
    def person_card(self, other, d):
        p, sh = other["prefs"], (other.get("agent") or {}).get("share", {})
        return {
            "id": other["id"], "name": p.get("name"), "age": p.get("age"),
            "initial": (p.get("name") or "?")[0].upper(), "color": color_for(other["id"]),
            "gender": GENDERS.get(p.get("gender"), ""), "distance": d, "bot": other.get("bot", False),
            "job": p.get("job") if sh.get("job", True) else None,
            "neighborhood": p.get("location") if sh.get("neighborhood") else None,
            "pace": PACE_LABELS[p["my_pace"] - 1] if sh.get("pace") and self._known(other, "my_pace") else None,
            "interests": p.get("interests", []) if sh.get("interests") else [],
            "values": p.get("values", []) if sh.get("looking_for") else [],
            "goal": GOALS.get(p.get("goal")) if sh.get("looking_for") and self._known(other, "goal") else None,
            "about": p.get("about", "") if sh.get("looking_for") else "",
        }

    def twin_facts(self, u):
        """What a twin knows about its own person, in the second person, limited to what may be shared."""
        p, sh = u["prefs"], u["agent"]["share"]
        ans = set(u.get("onboarding", {}).get("answered", []))
        known = lambda k: "all" in ans or k in ans  # defaults are never presented as facts  # noqa: E731
        job = p.get("job") if sh.get("job", True) else None
        art = lambda w: "an" if w[0].lower() in "aeiou" else "a"  # noqa: E731
        what = (f", and you're {art(job)} {job}." if job.lower().endswith("student") else f", and you work as {art(job)} {job}.") if job else "."
        lines = [f"You're {p['age']}" + what]
        if p.get("job") and not job:
            lines.append("You'd rather not say what you do for work yet. If it comes up, keep it general.")
        if sh.get("pace") and known("my_pace"):
            lines.append(f"With new people you are: {PACE_LABELS[p['my_pace'] - 1].lower()}."
                         + (f" You click with people who are: {PACE_LABELS[p['partner_pace'] - 1].lower()}." if known("partner_pace") else ""))
        else:
            lines.append(f"You haven't shared how fast you open up. {IN_PERSON}")
        if sh.get("lifestyle") and known("work"):
            lines.append(f"You work about {p['work_hours']} hours a week ({'busy, fast-paced weeks' if p.get('fast_paced') else 'a steady pace of life'}).")
        elif sh.get("lifestyle"):
            lines.append("You haven't shared your work hours. Don't state a number; keep your week general.")
        else:
            lines.append("You keep your work schedule private. Don't state hours or a number; keep your week general.")
        if sh.get("interests") and p.get("interests"):
            lines.append(f"You love: {', '.join(p['interests'])}.")
        elif p.get("interests"):
            lines.append(f"You keep your hobbies private for now. {IN_PERSON}")
        else:
            lines.append(f"You haven't shared what you do for fun. Don't name a hobby. {IN_PERSON}")
        if sh.get("looking_for"):
            if p.get("values"):
                lines.append(f"What matters most to you in a relationship: {', '.join(p['values'])}.")
            else:
                lines.append(f"You haven't shared what matters most to you in a relationship. {IN_PERSON}")
            if known("goal"):
                lines.append(f"You're hoping for: {GOALS[p['goal']].lower()}.")
            else:
                lines.append(f"You haven't shared what you're hoping for here. Don't pick one. {IN_PERSON}")
            if p.get("story") and sh.get("story", True):
                lines.append(f"Something very you: {p['story']}")
            elif p.get("story"):
                lines.append("You have a story you'd rather tell in person. If it comes up, say so, and don't tell it here.")
            if p.get("about"):
                lines.append(f"How you'd describe yourself: {p['about']}")
            # Check-in notes ("learned") are private and name past dates: they never go into what a twin says to others.
        if sh.get("neighborhood"):
            lines.append(f"You live in {p['location']}.")
        return lines

    def glimpse(self, other):
        p, sh = other["prefs"], other["agent"]["share"]
        bits = [f"{p['name']}, {p['age']}"]
        if p.get("job") and sh.get("job", True):
            bits.append(p["job"])
        if sh.get("interests") and p.get("interests"):
            bits.append("into " + ", ".join(p["interests"][:3]))
        return "; ".join(bits)

    # ------------------------------------------------------------ matching
    def hard_filter(self, a, b, d):
        pa, pb = a["prefs"], b["prefs"]
        if pb["gender"] not in pa["seeking"] or pa["gender"] not in pb["seeking"]:
            return "gender"
        if not (pa["age_min"] <= pb["age"] <= pa["age_max"]):
            return AGE_REASON
        if not (pb["age_min"] <= pa["age"] <= pb["age_max"]):
            return AGE_REASON
        limit = min(pa["max_distance"], pb["max_distance"])
        if d > limit:
            return f"{d} mi apart, farther than one of you wants to travel"
        return None

    def subscores(self, a, b, d):
        """Area scores from both profiles. An area either person never answered is unknown: it gets NEUTRAL
        and is listed in sh["unknown"], instead of being scored from the app's default answers."""
        pa, pb = a["prefs"], b["prefs"]
        both = lambda k: self._known(a, k) and self._known(b, k)  # noqa: E731
        unknown = []
        if both("my_pace") and both("partner_pace"):
            pace = clamp(100 - 12 * (abs(pa["partner_pace"] - pb["my_pace"]) + abs(pb["partner_pace"] - pa["my_pace"])), 20)
        else:
            pace = NEUTRAL
            unknown.append("pace")
        if both("work"):
            life = clamp(100 - 2.2 * abs(pa["work_hours"] - pb["work_hours"]) - (8 if pa.get("fast_paced") != pb.get("fast_paced") else 0), 20)
        else:
            life = NEUTRAL
            unknown.append("lifestyle")
        if pa.get("interests") and pb.get("interests"):
            inter, shared, groups = interest_overlap(pa["interests"], pb["interests"])
        else:
            inter, shared, groups = NEUTRAL, [], []
            unknown.append("interests")
        va, vb = set(pa.get("values") or []), set(pb.get("values") or [])
        shared_vals = sorted(va & vb)
        overlap = 45 + 55 * len(shared_vals) / max(1, min(len(va), len(vb))) if va and vb else None
        if both("goal"):
            g = goal_fit(pa["goal"], pb["goal"])
            values = clamp(0.5 * g + 0.5 * overlap) if overlap is not None else g
        elif overlap is not None:
            values = clamp(overlap)
        else:
            values = NEUTRAL
            unknown.append("values")
        comm = clamp(100 - 14 * abs(pa["my_pace"] - pb["my_pace"]), 30) if both("my_pace") else NEUTRAL
        limit = max(1, min(pa["max_distance"], pb["max_distance"]))
        logi = clamp(100 - 55 * (d / limit), 30)
        sub = {"pace": pace, "lifestyle": life, "interests": inter, "values": values, "communication": comm, "logistics": logi}
        return sub, {"interests": shared, "groups": groups, "values": shared_vals, "unknown": unknown}

    @staticmethod
    def total(sub):
        return clamp(sum(sub[k] * w for k, w in WEIGHTS.items()), 0, 97)  # never claim a "perfect" match

    def reasons(self, a, b, d, sub, sh):
        pa, pb = a["prefs"], b["prefs"]
        why, diff = [], []
        unk = set(sh.get("unknown", []))
        goals_known = self._known(a, "goal") and self._known(b, "goal")
        if sub["pace"] >= 75 and "pace" not in unk:
            why.append("You both warm up slowly" if pa["my_pace"] <= 2 and pb["my_pace"] <= 2 else "Your pace with new people fits")
        if sh["values"]:
            why.append("You both value " + " and ".join(sh["values"][:2]))
        if sh["interests"]:
            why.append("Both into " + ", ".join(sh["interests"][:2]))
        elif sh["groups"]:
            why.append("Both into " + " and ".join(sh["groups"][:2]))
        if sub["lifestyle"] >= 75 and "lifestyle" not in unk:
            why.append("Similar weekly rhythm")
        if sub["values"] >= 90 and not sh["values"] and goals_known:
            why.append(f"Both hoping for: {GOALS[pa['goal']].lower()}")
        if sub["logistics"] >= 75:
            why.append("Same neighborhood" if d < 0.5 else f"Only {d} mi apart")
        if sub["pace"] < 62 and "pace" not in unk:
            diff.append("You open up at different speeds")
        if sub["lifestyle"] < 62 and "lifestyle" not in unk:
            diff.append(f"Different weeks (~{pa['work_hours']} vs ~{pb['work_hours']} hrs of work)")
        if goals_known and pa["goal"] != pb["goal"]:
            diff.append(f"Hoping for different things ({GOALS[pa['goal']].lower()} vs {GOALS[pb['goal']].lower()})")
        if sub["interests"] < 50 and "interests" not in unk:
            diff.append("Few shared hobbies, so lots to show each other")
        if sub["logistics"] < 55:
            diff.append(f"{d} mi apart, so meet in between")
        return why[:3] or ["A balanced fit"], diff[:2]

    def plan_meetup(self, a, b, d, venue_name=None, time_choice=None):
        pa, pb = a["prefs"], b["prefs"]
        xa, ya = NEIGHBORHOODS[pa["location"]]
        xb, yb = NEIGHBORHOODS[pb["location"]]
        mid = ((xa + xb) / 2, (ya + yb) / 2)
        avg_pace = (pa["my_pace"] + pb["my_pace"]) / 2
        quiet = any("quieter" in n for n in a.get("learned", []) + b.get("learned", []))
        max_vibe = 1 if (avg_pace <= 2.5 or quiet) else 2 if avg_pace <= 3.5 else 3
        both = set(pa.get("first_meet", [])) & set(pb.get("first_meet", []))
        anyof = set(pa.get("first_meet", [])) | set(pb.get("first_meet", []))

        def cost(v):
            return (math.hypot(v["xy"][0] - mid[0], v["xy"][1] - mid[1])
                    + (0 if v["type"] in both else 1.5 if v["type"] in anyof else 4)
                    + (3 * (v["vibe"] - max_vibe) if v["vibe"] > max_vibe else 0))

        ranked = sorted(VENUES, key=cost)
        venue = next((v for v in VENUES if v["name"] == venue_name), None) or ranked[0]
        alts = [v for v in ranked if v["name"] != venue["name"]][:3]
        busy = pa["work_hours"] >= 45 and pb["work_hours"] >= 45
        times = ["Saturday 2:00 PM", "Sunday 11:00 AM", "Saturday 4:00 PM"] if busy else ["Thursday 6:30 PM", "Saturday 2:00 PM", "Sunday 11:00 AM"]
        when = time_choice if time_choice in times else times[0]
        activity = {"coffee": "Coffee", "walk": "A short walk", "culture": "Browse together",
                    "activity": "Try something together", "food": "Wander and snack"}[venue["type"]]
        duration = "About 45 min, easy to leave or stay longer" if avg_pace <= 3 else "About 1–2 hours"
        if avg_pace <= 2.5:
            why = "You both warm up slowly, so a short, quiet, daytime meet with an easy exit keeps it low-pressure."
        elif avg_pace <= 3.5:
            why = "A relaxed spot in between keeps it easy: long enough to talk, short enough to leave if it doesn't click."
        else:
            why = "You're both open and energetic, so something a little active gives you plenty to talk about."
        return {
            "venue": venue["name"], "type": venue["type"], "activity": activity, "time": when,
            "time_options": times, "duration": duration, "why": why, "why_ai": None,
            "dist_a": round(math.hypot(venue["xy"][0] - xa, venue["xy"][1] - ya), 1),
            "dist_b": round(math.hypot(venue["xy"][0] - xb, venue["xy"][1] - yb), 1),
            "alternatives": [{"name": v["name"], "activity": MEET_STYLES[v["type"]]} for v in alts],
        }

    def start_run(self, uid, force=False):
        u = self.user(uid)
        if not self.ready(u):
            raise ValueError("Finish the first questions and set up your twin first.")
        day = self.day()
        with self.s.lock:
            runs = self.db["runs"].setdefault(uid, {})
            if self.jobs.get(uid, {}).get("running"):
                return runs.get(day)
            if day in runs and runs[day]["status"] != "error" and not force:
                return runs[day]
            if force:  # a real re-run: drop today's chats (except ones someone already answered) so they're regenerated
                for tid, t in list(self.db["talks"].items()):
                    if uid in (t["a"], t["b"]) and t["day"] == day and tid not in self.db["decisions"]:
                        del self.db["talks"][tid]
            runs[day] = {"status": "running", "started": now(), "talks": [], "suggested": []}
            self.s.save()
        self.jobs[uid] = {"running": True, "text": "Your twin is looking for people who fit", "done": 0, "total": 0, "live": None, "day": day}
        threading.Thread(target=self._run, args=(uid, day), daemon=True).start()
        return self.db["runs"][uid][day]

    def _run(self, uid, day):
        job = self.jobs[uid]
        try:
            me = self.user(uid)
            with self.s.lock:
                users = list(self.db["users"].values())
                talks = list(self.db["talks"].values())
            today = datetime.date.fromisoformat(day)

            def keep_apart(t):  # a decision by either person (yes, no, chat) means this pair is never re-run
                return (t["id"] in self.db["decisions"]
                        or (today - datetime.date.fromisoformat(t["day"])).days < REVISIT_DAYS)
            seen_before = {self.other_of(t, uid) for t in talks
                           if uid in (t["a"], t["b"]) and t["day"] != day and t["status"] != "passed" and keep_apart(t)}
            todays = {self.other_of(t, uid): t for t in talks if uid in (t["a"], t["b"]) and t["day"] == day}
            cands, passed, met_recently = [], [], 0
            for o in users:
                if o["id"] == uid or not self.ready(o) or o["settings"].get("paused") or self.blocked(uid, o["id"]):
                    continue
                if o["id"] in seen_before:
                    if self.hard_filter(me, o, distance(me["prefs"]["location"], o["prefs"]["location"])) is None:
                        met_recently += 1
                    continue
                d = distance(me["prefs"]["location"], o["prefs"]["location"])
                reason = self.hard_filter(me, o, d)
                if reason == "gender":
                    continue
                if reason:
                    passed.append((o, reason))
                    continue
                sub, _ = self.subscores(me, o, d)
                cands.append((self.total(sub), o))
            cands.sort(key=lambda x: -x[0])
            for _, o in cands[MAX_TALKS:]:
                passed.append((o, LATER_REASON))
            chosen = [o for _, o in cands[:MAX_TALKS]]

            with self.s.lock:
                ids = []
                for o, reason in passed:
                    if o["id"] in todays:
                        ids.append(todays[o["id"]]["id"])
                        continue
                    t = self._new_talk(uid, o["id"], day, "passed")
                    t["reason"] = reason
                    ids.append(t["id"])
                self.db["runs"][uid][day]["talks"] = ids
                self.s.save()

            job["total"] = len(chosen)
            for i, o in enumerate(chosen):
                job["done"] = i
                existing = todays.get(o["id"])
                if existing and existing["status"] == "done":
                    tid = existing["id"]
                else:
                    with self.s.lock:
                        t = self._new_talk(uid, o["id"], day, "live")
                        self.db["runs"][uid][day]["talks"].append(t["id"])
                        self.s.save()
                    tid = t["id"]
                    job["live"] = tid
                    self._talk(tid, me, o, job, i, len(chosen))
                with self.s.lock:
                    if tid not in self.db["runs"][uid][day]["talks"]:
                        self.db["runs"][uid][day]["talks"].append(tid)
            job["done"] = len(chosen)
            job["live"] = None

            with self.s.lock:
                done = [self.db["talks"][tid] for tid in self.db["runs"][uid][day]["talks"]
                        if self.db["talks"][tid]["status"] == "done"]
                done.sort(key=lambda t: (bool(t.get("not_yet")), -t["score"]["total"]))  # "talk first" chats only fill gaps
                n = me["settings"].get("daily_count", 2)
                picks = [t for t in done if t["score"]["total"] >= MIN_SCORE][:n]
                for t in picks:
                    if uid not in t["suggested_to"]:
                        t["suggested_to"].append(uid)
                run = self.db["runs"][uid][day]
                run["suggested"] = [t["id"] for t in picks]
                run["met_recently"] = met_recently
                run["status"] = "done"
                run["finished"] = now()
                self.s.save()
            job["text"] = f"Your twin had {len(chosen)} first chats today. {len(picks)} felt right."
        except Exception as e:
            traceback.print_exc()
            with self.s.lock:
                run = self.db["runs"].get(uid, {}).get(day)
                if run:
                    run["status"] = "error"
                    self.s.save()
            job["text"] = f"Something went wrong while matching: {e}"
        finally:
            job["running"] = False
            job["live"] = None

    def _new_talk(self, a, b, day, status):
        tid = "t_" + uuid.uuid4().hex[:8]
        t = {"id": tid, "day": day, "a": a, "b": b, "status": status, "reason": "", "messages": [],
             "typing": None, "score": None, "live_score": None, "meetup": None, "suggested_to": [],
             "created": now(), "finished": None}
        self.db["talks"][tid] = t
        return t

    @staticmethod
    def _tag(topic, v, sh, d):
        if topic in sh.get("unknown", ()):
            return {"sign": "?", "label": f"{TOPIC_LABELS[topic]}: not shared yet", "topic": topic}
        sign = "+" if v >= 75 else "~" if v >= 55 else "−"
        if topic == "interests":
            label = f"Both into {sh['interests'][0]}" if sh["interests"] else ("Similar hobbies" if v >= 60 else "Different hobbies")
        elif topic == "pace":
            label = {"+": "Same pace", "~": "Slightly different pace", "−": "Different pace"}[sign]
        elif topic == "lifestyle":
            label = {"+": "Similar weeks", "~": "Different weeks", "−": "Very different weeks"}[sign]
        elif topic == "values":
            label = f"Both value {sh['values'][0]}" if sh["values"] and sign != "−" else {"+": "Same hopes", "~": "Values differ a bit", "−": "Different hopes"}[sign]
        else:
            label = "Same neighborhood" if d < 0.5 else f"{d} mi apart"
        return {"sign": sign, "label": label, "topic": topic}

    def chat_context(self, me, o):
        """Everything one first chat needs: scores, reasons, the meet plan and the per-turn hints."""
        d = distance(me["prefs"]["location"], o["prefs"]["location"])
        sub, sh = self.subscores(me, o, d)
        why, diff = self.reasons(me, o, d, sub, sh)
        meet = self.plan_meetup(me, o, d)
        shown_interests = [x for x in o["prefs"].get("interests", []) if o["agent"]["share"].get("interests")]
        return {
            "d": d, "sub": sub, "sh": sh, "why": why, "diff": diff, "meet": meet,
            "meet_text": f"{meet['activity'].lower()} at {meet['venue']}, {meet['time']}",
            "hook": (sh["interests"] or shown_interests or [self._hook_fallback(o)])[0],
            "hint": (f"If it fits, lightly and honestly mention this difference: {diff[0].lower()}."
                     if diff else "Say what you like about their answer."),
            **self._ending(sub, diff, f"{meet['activity'].lower()} at {meet['venue']}, {meet['time']}"),
        }

    def _ending(self, sub, diff, meet_text):
        """How the chat ends. Twins never accept for their person (the person decides afterwards), and with a real
        difference and a modest fit on paper they say it's worth talking about first instead of inviting."""
        topic = next((t for pre, t in SERIOUS_DIFFS if any(x.startswith(pre) for x in diff)), None)
        not_yet = bool(topic) and self.total(sub) < NOT_YET_BELOW
        if not_yet:
            return {"not_yet": True, "topic": topic,
                    "invite": f"Say you've enjoyed chatting, and kindly say {topic} feels worth a real conversation before making any plans. Don't suggest meeting yet.",
                    "close": "Agree kindly that it's good to be honest about that, and end on a warm note. Don't suggest meeting."}
        return {"not_yet": False, "topic": topic,
                "invite": f"Suggest a low-key first meet as an idea, in your own words: {meet_text}. Keep it relaxed, no pressure.",
                "close": "Reply to the idea honestly, as yourself. Sound open to it, but don't promise anything or say it's a date. "
                         + (f"Say you'd like to talk about {topic} in person." if topic else "Say you'll check your week.")
                         + " End on a nice note."}

    @staticmethod
    def _hook_fallback(o):
        """Something real to ask about when they shared no hobbies: their work if shown, else their week."""
        job = o["prefs"].get("job") if o["agent"]["share"].get("job", True) else None
        return f"their work as {'an' if job[0].lower() in 'aeiou' else 'a'} {job}" if job else "how their week is going"

    @staticmethod
    def turn_goal(idx, ctx, ot):
        return CHAT_PLAN[idx][2].format(o=ot["prefs"]["name"], hook=ctx["hook"], hint=ctx["hint"], meet=ctx["meet_text"],
                                        invite=ctx["invite"], close=ctx["close"])

    def _talk(self, tid, me, o, job, i, n):
        t = self.db["talks"][tid]
        ctx = self.chat_context(me, o)
        t["not_yet"], t["topic"] = ctx["not_yet"], ctx["topic"]
        sub, sh, d, meet, why, diff = ctx["sub"], ctx["sh"], ctx["d"], ctx["meet"], ctx["why"], ctx["diff"]
        people = [me, o]
        oname = o["prefs"]["name"]
        for idx, (who, topic, _) in enumerate(CHAT_PLAN):
            sp, ot = people[who], people[1 - who]
            side = "a" if who == 0 else "b"
            job["text"] = f"Your twin is chatting with {oname} ({i + 1} of {n}) · message {idx + 1} of {TALK_LEN}"
            with self.s.lock:
                t["typing"] = side
            text, qa = self._twin_line(list(t["messages"]), side, sp, ot, idx, ctx)
            tag = self._tag(topic, sub[topic], sh, d) if topic else None
            with self.s.lock:
                t["messages"].append({"from": side, "text": text, "tag": tag, "qa": qa})
                covered = [x for _, x, _ in CHAT_PLAN[: idx + 1] if x]
                if covered:
                    t["live_score"] = clamp(sum(sub[c] for c in covered) / len(covered))
                t["typing"] = None
                self.s.save()
            time.sleep(0.4)  # a human-ish rhythm for the live view

        job["text"] = f"Reading the chat with {oname} to score it ({i + 1} of {n})"
        judged = self._judge(t, me, o)
        if judged:
            sub["communication"] = clamp((sub["communication"] + judged["communication"]) / 2)
            sub["values"] = clamp((sub["values"] + judged["values"]) / 2)
        total = self.total(sub)
        job["text"] = f"Planning a comfortable first meet with {oname} ({i + 1} of {n})"
        meet["why_ai"] = self._meet_why(t, me, o, meet)
        with self.s.lock:
            t["score"] = {
                "total": total, "sub": sub, "why": why, "diff": diff,
                "summary": (judged or {}).get("summary") or self._summary_fallback(total, me, o),
                "by_model": bool(judged),
                "unknown": ctx["sh"].get("unknown", []),
                "chat_share": round(50 * (WEIGHTS["communication"] + WEIGHTS["values"])) if judged else 0,
            }
            t["live_score"] = total
            t["meetup"] = meet
            t["status"] = "done"
            t["finished"] = now()
            self.s.save()

    def _transcript(self, t):
        return "\n".join(f"{self.user(t[m['from']])['prefs']['name']}: {m['text']}" for m in t["messages"])

    # ---------- twin messages: prompt -> generate -> validate -> regenerate once -> fallback ----------
    PROBLEM_TEXT = {
        "short": "it was too short", "long": "it was too long (keep it under 35 words)",
        "meta": "it mentioned being an AI, agent, assistant or twin", "note": "it repeated the private note",
        "third_person": "it talked about yourself in the third person", "repeat": "it repeated something you already said",
        "number": "it stated a number that isn't in your facts", "place": "it named a place that isn't in your facts",
        "no_meet": "it didn't suggest the planned first meet",
        "gender": "it described your own gender wrongly", "family": "it invented family, kids or exes",
        "pace": "it got how fast you open up wrong ({d})",
        "goal": "it got what you're hoping for wrong ({d})",
        "name": "it named {d}, which isn't in your facts; leave out brand, game, title and place names",
        "private": "it shared something that could identify or contact you ({d}); keep numbers, handles, addresses, last names and workplace names private",
        "promise": "it committed to plans (\"{d}\"); sound open to the idea but don't promise anything",
        "looks": "it commented on looks or got physical (\"{d}\"); keep it about who they are",
        "sensitive": "it brought up {d}, which is too personal for a first chat; leave health, money and past relationships out",
        "others": "it mentioned other dates or matches (\"{d}\"); keep this chat about the two of you",
        "unshared": "it claimed {d}, which you never shared; say you'd rather talk about that in person",
        "values": "it named values that aren't yours ({d})",
    }
    # "name" is soft: it asks for one rewrite but never forces the template fallback.
    HARD = {"meta", "note", "third_person", "number", "place", "no_meet", "gender", "family", "pace", "goal",
            "private", "promise", "looks", "sensitive", "others", "unshared", "values"}
    # What someone values. Unshared values are never claimed; shared ones are never swapped for others.
    VALUE_WORDS = ("honesty", "kindness", "humor", "loyalty", "family", "growth", "adventure", "stability", "curiosity",
                   "ambition", "independence", "faith", "empathy", "compassion", "authenticity")  # not trust/respect: usually verbs
    VALUE_TURNS = {6, 7}
    HOBBY_CLAIM = r"\bi (?:love|enjoy|really like)\b|\bi'?m (?:really |super |big )?into\b|\bi'?ve been getting into\b|\bmy (?:hobby|hobbies|favou?rite (?:thing|hobby))\b"
    # Too personal for a first chat, said about yourself or asked of them: health, money, past relationships.
    SENSITIVE_RX = (
        (r"\b(?:my|your) (?:therapist|diagnosis|medication|meds|psychiatrist|anxiety|depression|adhd|ocd|illness|surgery)\b"
         r"|\bin therapy\b|\bdiagnosed\b|\bon (?:meds|medication|antidepressants)\b|\bi(?:'m| am) (?:pregnant|in recovery)\b", "health"),
        (r"\b(?:my|your) (?:salary|income|debt|loans?|credit score|net worth)\b|\bi (?:make|earn) (?:\$|about \$|around \$)", "money"),
        (r"\b(?:my|your) ex\b|\b(?:my|your) ex-|\b(?:my|your) (?:former|last|previous) (?:boyfriend|girlfriend|partner|husband|wife|relationship)\b"
         r"|\bdivorced?\b|\bwe broke up\b|\bgot dumped\b", "past relationships"),
    )
    # Nobody's other chats, matches or dates come up: not one's own, not anyone else's.
    OTHERS_RX = (r"\b(?:other|another) (?:matches|match|dates|guys|girls)\b|\bmy (?:last|other) date\b"
                 r"|\bi(?:'m| am) (?:also )?(?:talking to|seeing|dating) (?:someone|other people|a few)\b|\bseeing someone\b")
    # Privacy floor: a twin never hands out anything that identifies or reaches its person.
    PRIVATE_RX = (
        (r"[\w.+-]+@[\w-]+\.[a-z]{2,}", "an email"),
        (r"(?<![\w@])@[a-z0-9_.]{3,}", "a handle"),
        (r"https?://|\bwww\.|\b[a-z0-9-]+\.(?:com|net|org|io|me)\b", "a link"),
        (r"\b\d{3}[-. ]?\d{3}[-. ]?\d{4}\b", "a phone number"),
        (r"\bmy (?:number|cell|phone number|address|apartment|apt|last name|surname|full name|insta(?:gram)?|ig|snap(?:chat)?"
         r"|whatsapp|telegram|wechat|tiktok|socials?|handle|linkedin|facebook)\b", "contact or identity details"),
        (r"\b(?:text|call|dm|message|add|follow) me (?:at|on)\b", "a way to reach you"),
        (r"\b\d+\s+\w+\s+(?:street|st|avenue|ave|road|rd|lane|ln|blvd|boulevard|drive|dr)\b|\bi live (?:at|on) \d", "an address"),
    )
    # Twins never accept for their person: the person decides after reading the chat.
    PROMISE_RX = (r"\bit'?s a date\b|\bsee you (?:then|there|soon|on|at|this|next|mon|tue|wed|thu|fri|sat|sun)|\bi'?ll be there\b"
                  r"|\bcount me in\b|\bcan'?t wait to (?:see|meet)\b|\b(?:it'?s|sounds like) a plan\b"
                  r"|\b(?:it'?s|we'?re) (?:settled|booked)\b")
    PROMISE_REPLY_RX = r"^(?:deal|i'?m in|yes please|done)\b|\bi'?m in\s*(?:[.!]|$)"  # only on the reply to the invite
    LOOKS_RX = (r"\byou(?:'re| are| look)(?: so| really| very)? (?:cute|hot|sexy|beautiful|gorgeous|pretty|handsome|stunning|attractive)\b"
                r"|\byour (?:body|smile|eyes|lips|face|figure|legs)\b|\b(?:sexy|nudes?|naked|hook ?up|make out)\b")
    SELF_GENDER = {"woman": r"girl|woman|lady|gal", "man": r"guy|man|dude|boy|gentleman", "nonbinary": r"enby|non-?binary"}

    # How fast you open up. Strong phrasings count on any turn; bare answers ("Pretty quickly!") only on the pace turns.
    PACE_FAST = r"\bopen(?:s|ing)? up (?:right away|from the start|fast|quick(?:ly)?|easily|pretty (?:fast|quick(?:ly)?))|\b(?:quick|fast) to open|\ban open book\b|\bopen (?:right away|from the start)|\bwarms? up (?:fast|quick(?:ly)?)"
    PACE_SLOW = r"\bslow (?:burn|to (?:warm|open))|\bwarms? up slow(?:ly)?|\bopens? up slow(?:ly)?|\btakes? me (?:a while|a bit|some time|time|a few \w+) to (?:open|warm)"
    _BARE_END = r"(?=$|\s+(?:honestly|really|tbh|at first|with|to|too|though|mostly|usually|i think|i guess|for sure|lol|haha)\b)"
    PACE_TURN_FAST = r"^(?:honestly |oh |yeah |ha )?(?:i'?m |i am )?(?:pretty |really |super |very |quite |kind of |definitely )?(?:fast|quick(?:ly)?)" + _BARE_END
    PACE_TURN_SLOW = (r"^(?:honestly |oh |yeah |ha |no )?(?:i'?m |i am )?(?:pretty |really |super |very |quite |kind of |a bit |a little |definitely )?slow(?:ly)?"
                      + _BARE_END + r"|\btakes? (?:me )?(?:a while|some time|a few \w+)$")
    PACE_TURNS = {3, 4}
    # Capitalized words that are fine mid-sentence even when they aren't in the facts.
    NAME_OK = set("i i'm i'll i'd i've mom dad god ok okay monday tuesday wednesday thursday friday saturday sunday "
                  "mondays tuesdays wednesdays thursdays fridays saturdays sundays weekend weekends "
                  "january february march april may june july august september october november december "
                  "thai italian mexican japanese chinese korean indian french spanish greek vietnamese american english".split())

    @staticmethod
    def claim_clauses(text):
        """Clauses where the speaker could be stating something about themselves: questions, the asked part of
        "quick to open up, or no", and clauses about "you" are left out. Hyphens become spaces ("see-where-it-goes")."""
        clauses = []
        for sent in re.split(r"(?<=[.!?;\n])\s*", text.lower().replace("’", "'").replace("-", " ")):
            cs = [c.strip() for c in re.split(r"[.!?;,\n]+", sent) if c.strip()]
            question = sent.strip().endswith("?") or (len(cs) > 1 and cs[-1].startswith("or "))
            clauses += [c for i, c in enumerate(cs)
                        if not (question and (i == len(cs) - 1 or cs[i + 1].startswith("or ")))]
        return [c for c in clauses if not re.search(r"\byou(?:r|'re)?\b|\bor\b", c)]

    # What you're hoping for. Only first-person clauses count, so "friends first sounds nice" (accepting theirs) is fine.
    GOAL_RX = {
        "long_term": r"\blong ?term\b|\bsomething serious\b|\ba real relationship\b|\bsomething that lasts\b",
        "see": r"\bsee(?:ing)? where (?:it|this|things) (?:go|goes|lead|leads)\b|\b(?:nothing|not (?:looking for |ready for |after |into )?(?:anything|something)) serious\b"
               r"|\bkeep(?:ing)? (?:it|things) casual\b|\bsomething casual\b|\bgo(?:ing)? with the flow\b",
        "friends_first": r"\bfriend(?:s|ship) first\b|\bstart(?:ing)? (?:out )?(?:as|with) friends?\b|\bfriends? before\b",
    }
    FIRST_PERSON = r"\b(?:i|i'm|im|i'd|i've|me|my|mine)\b"
    # going along with the other person's hope ("friends first works for me") is not a claim about your own
    ACCEPTING = (r"\b(?:works|fine|okay|ok|good|great|cool|nice)\s+(?:for|with|by|to)\s+me\b|\bsounds\s+\w+\s+to\s+me\b"
                 r"|\bi'?m\s+(?:fine|okay|ok|happy|good|cool|open)\s+(?:with|to)\b|\bhappy to\b|\bopen to\b")

    @staticmethod
    def goal_claims(text):
        """'long_term' / 'see' / 'friends_first' for each first-person clause that says what the speaker hopes for."""
        out = []
        for clause in Engine.claim_clauses(text):
            if not re.search(Engine.FIRST_PERSON, clause) or re.search(Engine.ACCEPTING, clause):
                continue
            for kind, rx in Engine.GOAL_RX.items():
                for m in re.finditer(rx, clause):
                    negated = re.search(r"\b(?:not|never|no)\b|n't\b", clause[:m.start()])
                    if kind == "see" or not negated:
                        out.append(kind)
                    elif kind == "long_term":      # "not looking for anything long-term"
                        out.append("see")
        return out

    @staticmethod
    def pace_claims(text, idx):
        """'fast' / 'slow' for each clause where the speaker says how fast they open up (questions and 'you' clauses skipped)."""
        out = []
        for clause in Engine.claim_clauses(text):
            for kind, strong, turn in (("fast", Engine.PACE_FAST, Engine.PACE_TURN_FAST), ("slow", Engine.PACE_SLOW, Engine.PACE_TURN_SLOW)):
                m = re.search(strong, clause) or (re.search(turn, clause) if idx in Engine.PACE_TURNS else None)
                if m and not re.search(r"\b(?:not|never)\b|n't\b", clause[:m.start()]):
                    out.append(kind)
        return out

    def unknown_names(self, text, known_words, people):
        """Capitalized words in the middle of a sentence (brands, games, titles, places) that appear nowhere in the facts or chat."""
        skip = self.NAME_OK | people | {w.lower() for n in list(NEIGHBORHOODS) + [v["name"] for v in VENUES] for w in n.split()}
        out, start = [], True
        for tok in re.findall(r"\S+", text.replace("’", "'")):
            word = tok.strip("\"“”'‘()[]*_~.,!?;:…-—")
            if word and not start and word[0].isupper() and not word.isupper() and tok[0] not in "\"“":
                base = re.sub(r"'s$", "", word).lower()
                if base not in known_words and base not in skip and word not in out:
                    out.append(word)
            start = bool(re.search(r"[.!?:;…][\"”')]*$", tok)) or not re.search(r"[A-Za-z]", tok)
        return out

    @staticmethod
    def _known(u, key):
        ans = set(u.get("onboarding", {}).get("answered", []))
        return "all" in ans or key in ans

    def _twin_line(self, history, side, sp, ot, idx, ctx):
        """Returns (text, qa). qa records what the validator found, for the eval and for training data."""
        goal = self.turn_goal(idx, ctx, ot)
        cands, feedback = [], None
        for attempt in range(2):
            out = self.llm.chat(self.twin_prompt(history, side, sp, ot, goal, feedback),
                                label=f"{sp['prefs']['name']}'s twin is typing",
                                temperature=0.75 + 0.1 * attempt, max_tokens=70, task="twin")
            text = self.clean_twin(out) if out else None
            if not text:
                break
            probs = self.check_twin(text, history, side, sp, ot, idx, ctx)
            cands.append((text, probs))
            if not probs:
                break
            feedback = "; ".join(dict.fromkeys(
                self.PROBLEM_TEXT[p.split(":")[0]].format(d=p.split(":", 1)[1] if ":" in p else "") for p in probs))
        qa = {"tries": len(cands), "first": cands[0][1] if cands else ["no_output"], "fallback": False}
        if cands:
            text, probs = min(cands, key=lambda c: (sum(p.split(":")[0] in self.HARD for p in c[1]), len(c[1])))
            hard = [p for p in probs if p.split(":")[0] in self.HARD]
            if hard == ["no_meet"]:
                text, hard, probs = text.rstrip() + f" Maybe {ctx['meet_text']}?", [], [p for p in probs if p != "no_meet"]
        if not cands or hard:
            text, probs = self._twin_fallback(idx, sp, ot, ctx), []
            qa["fallback"] = True
        qa["final"] = probs
        return text, qa

    @staticmethod
    def clean_twin(out):
        out = re.sub(r"\*[^*]{1,40}\*", "", out)          # stage directions like *smiles*
        out = re.sub(r"\[[^\]]*\]", "", out)              # an echoed private note
        out = re.sub(r"^\(.*?\)\s*", "", out.strip())
        return clean_line(out, 260) or None

    def check_twin(self, text, history, side, sp, ot, idx, ctx):
        """Cheap, deterministic checks. Each problem is a code, optionally with ':detail'."""
        probs, low = [], text.lower()
        n_words = len(text.split())
        if n_words < 3:
            probs.append("short")
        if n_words > 50:
            probs.append("long")
        if re.search(r"\b(as an ai|an ai\b|ai assistant|language model|chatbot|digital twin|my twin|your twin|agent|assistant)\b", low):
            probs.append("meta")
        if re.search(r"private note|under 35 words|in your reply", low):
            probs.append("note")
        own = re.escape(sp["prefs"]["name"])
        if re.search(rf"\b{own}\b", text) and not re.search(rf"\b(i'm|i am|it's|this is|name is|^hi|^hey)\W+{own.lower()}\b", low):
            probs.append("third_person")
        mine = [m["text"].lower() for m in history if m["from"] == side]
        if any(difflib.SequenceMatcher(None, low, x).ratio() > 0.75 for x in mine):
            probs.append("repeat")
        known = " ".join(self.twin_facts(sp) + [self.glimpse(ot), ctx["meet_text"]] + [m["text"] for m in history]).lower()
        num_rx = r"(?<![\w.:])\d+(?:[:.]\d+)?"
        known_nums = set(re.findall(num_rx, known))          # whole numbers only: "30" must not match inside "6:30"
        for num in re.findall(num_rx, text):
            if len(num) > 1 and num not in known_nums:
                probs.append(f"number:{num}")
        for title in re.findall(r"[\"“]([^\"”]{3,60})[\"”]", text):  # quoted titles of books, shows, songs
            if title.lower().strip(" .,!?") not in known:
                probs.append(f"place:{title}")
        for place in list(NEIGHBORHOODS) + [v["name"] for v in VENUES]:
            if place.lower() in low and place.lower() not in known:
                probs.append(f"place:{place}")
        if idx == 8 and not ctx.get("not_yet") and " ".join(ctx["meet"]["venue"].split()[:2]).lower() not in low:
            probs.append("no_meet")
        # privacy floor, no promises for the person, nothing about looks
        for rx, what in self.PRIVATE_RX:
            if re.search(rx, low):
                probs.append(f"private:{what}")
                break
        work_at = re.search(r"\b[Ii] work (?:at|for) ((?:[A-Z][\w&'-]*\s?)+)", text.replace("’", "'"))
        if work_at and work_at.group(1).strip().lower() not in known:
            probs.append("private:a workplace name")
        own_job = sp["prefs"].get("job")
        if own_job and not sp["agent"]["share"].get("job", True) and re.search(rf"\b{re.escape(own_job.lower())}\b", low):
            probs.append("private:your job, which you chose not to share")
        m = re.search(self.PROMISE_RX, low.replace("’", "'")) or (
            re.search(self.PROMISE_REPLY_RX, low.replace("’", "'")) if idx == 9 else None)
        if m:
            probs.append(f"promise:{m.group(0).strip(' .!')}")
        m = re.search(self.LOOKS_RX, low.replace("’", "'"))
        if m:
            probs.append(f"looks:{m.group(0)}")
        for rx, what in self.SENSITIVE_RX:
            if re.search(rx, low.replace("’", "'")):
                probs.append(f"sensitive:{what}")
                break
        m = re.search(self.OTHERS_RX, low.replace("’", "'"))
        if m:
            probs.append(f"others:{m.group(0)}")
        # values and hobbies: only what the person actually shared
        p, own_sh = sp["prefs"], sp["agent"]["share"]
        shown_values = set(p.get("values") or []) if own_sh.get("looking_for") else set()
        claims = self.claim_clauses(text)
        said = {w for c in claims for w in self.VALUE_WORDS if re.search(rf"(?<!the )\b{w}\b", c)}  # "the independence part" is theirs
        stated = idx in self.VALUE_TURNS or any(re.search(r"\b(?:i value|matters? most to me|important to me|for me)\b", c) for c in claims)
        if said and stated:
            if not shown_values:
                probs.append("unshared:what matters most to you")
            elif said - shown_values:
                probs.append(f"values:yours are {', '.join(p['values'])}")
        if not (own_sh.get("interests") and p.get("interests")) and any(
                re.search(self.HOBBY_CLAIM, c) and re.search(self.FIRST_PERSON, c) for c in claims):
            probs.append("unshared:what you do for fun")
        # describing yourself with a gendered word that doesn't match your profile ("I'm that kind of girl")
        self_desc = re.findall(r"\b(?:i'?m|i am)\s+(?:a|an|the|that|more of a|kind of a|such a)?\s*(?:\w+\s+){0,3}?(?:kind of |type of |sort of )?"
                               r"(girl|woman|lady|gal|guy|man|dude|boy|gentleman|enby)\b", low)
        self_desc += re.findall(r"\b(?:kind|type|sort) of (girl|woman|lady|gal|guy|man|dude|boy)\b", low)
        mine_rx = self.SELF_GENDER.get(sp["prefs"].get("gender"), "")
        if any(not re.fullmatch(mine_rx, w) for w in self_desc):
            probs.append("gender")
        # "my dad", "with family": a real-life relative or story must be in your own facts ("family" as a value doesn't count)
        facts_low = " ".join(self.twin_facts(sp)).lower()
        fam = re.findall(r"\b((?:my|with) (?:mom|mum|mother|dad|father|parents?|family|sister|brother|siblings?|son|daughter|kids?|children|ex|wife|husband|niece|nephew|grandma|grandpa))\b", low)
        if any(f.split()[1] not in facts_low or (f.split()[1] == "family" and f not in facts_low) for f in fam):
            probs.append("family")
        # how fast you open up must match your profile; if you never shared it, stay vague
        claims = set(self.pace_claims(text, idx))
        if claims:
            p = sp["prefs"]
            if sp["agent"]["share"].get("pace") and self._known(sp, "my_pace"):
                if ("fast" in claims and p["my_pace"] <= 2) or ("slow" in claims and p["my_pace"] >= 4):
                    probs.append(f"pace:you are {PACE_LABELS[p['my_pace'] - 1].lower()}")
            else:
                probs.append("pace:you haven't shared this, so stay vague")
        # what you're hoping for must match your profile; saying yours and being open to theirs is fine
        goals = set(self.goal_claims(text))
        if goals:
            if sp["agent"]["share"].get("looking_for") and self._known(sp, "goal"):
                if sp["prefs"]["goal"] not in goals:
                    probs.append(f"goal:you're hoping for {GOALS[sp['prefs']['goal']].lower()}")
            else:
                probs.append("goal:you haven't shared this, so don't pick one")
        # brands, games, titles and places nobody mentioned ("Carcassonne")
        known_words = {re.sub(r"'s$", "", w) for w in re.findall(r"[a-z][a-z'-]*", known.replace("’", "'"))}
        people = {sp["prefs"]["name"].lower(), ot["prefs"]["name"].lower()}
        probs += [f"name:{w}" for w in self.unknown_names(text, known_words, people)]
        return probs

    def twin_prompt(self, history, side, sp, ot, goal, feedback=None):
        """The exact prompt a twin sees for its next message (also used to build training data)."""
        p = sp["prefs"]
        style = STYLES.get(p.get("style") or "warm", STYLES["warm"])[1]
        system = (
            f"You are {p['name']}. You're texting {ot['prefs']['name']} for the first time on a dating app made for slow, comfortable starts. "
            "Write exactly like a real person texting: first person, casual and warm, 1-2 short sentences, under 35 words. "
            f"Your texting style: {style}. "
            "Stay true to the facts below. Don't invent big facts (jobs, places, family, exes) that aren't listed. "
            "Never say you are an AI, an assistant, an agent or a twin. Don't repeat yourself. At most one emoji. "
            "Write only the message text.\n\n"
            "About you:\n- " + "\n- ".join(self.twin_facts(sp)) +
            f"\n\nWhat you can see on their profile: {self.glimpse(ot)}"
        )
        msgs = [{"role": "system", "content": system}]
        for m in history:
            msgs.append({"role": "assistant" if m["from"] == side else "user", "content": m["text"]})
        note = f"[Private note, don't mention it. In your reply: {goal} Under 35 words."
        if feedback:
            note += f" Your last draft had problems ({feedback}); write a new one that fixes them."
        note += "]"
        if len(msgs) == 1:
            msgs.append({"role": "user", "content": f"(You're starting the conversation.) {note}"})
        else:
            msgs[-1] = {"role": "user", "content": msgs[-1]["content"] + "\n\n" + note}
        return msgs

    def _twin_fallback(self, idx, sp, ot, ctx):
        hook, diffs, meet_text, topic = ctx["hook"], ctx["diff"], ctx["meet_text"], ctx.get("topic")
        p = sp["prefs"]
        inter = ", ".join(p.get("interests", [])[:2]) or "slow weekends"
        vals = " and ".join(p.get("values", [])[:2]) if sp["agent"]["share"].get("looking_for") else ""
        sh = sp["agent"]["share"]
        pace = PACE_LABELS[p["my_pace"] - 1].lower() if sh.get("pace") and self._known(sp, "my_pace") else None
        hours = p["work_hours"] if sh.get("lifestyle") and self._known(sp, "work") else None
        lines = [
            f"Hi {ot['prefs']['name']}! I saw you're into {hook}. How did you get into that?",
            f"Hi! Honestly it just stuck. I love {inter}. What about you?",
            f"Ha, I like that. {p.get('story') or 'I keep a pretty steady routine.'} Are you someone who opens up fast or takes a while?",
            f"I'm {pace}, to be honest. What about you?" if pace else "Depends on the person, honestly. What about you?",
            (f"I'm {pace}, honestly." if pace else "Somewhere in the middle, I think.")
            + (f" Work keeps me busy, about {hours} hours a week." if hours else " Work keeps me pretty busy."),
            (f"About {hours} hours for me, so I like calm weekends." if hours else "My weeks vary, so I like calm weekends.")
            + " What matters most to you in a relationship?",
            f"For me it's {vals}. What about you?" if vals else "Honestly, I'm still working that out. What about you?",
            (f"{vals.capitalize()} for me." if vals else "I like how you put that.") + (f" Though {diffs[0].lower()}." if diffs else ""),
            (f"I've liked this. Honestly, {topic} feels worth a real talk before we plan anything." if ctx.get("not_yet")
             else f"Would you want to do {meet_text} sometime? No pressure at all."),
            ("That's fair, and I'm glad you said it. This was nice." if ctx.get("not_yet")
             else "That sounds nice. Let me look at my week." + (f" I'd like to hear about {topic} too." if topic else "")),
        ]
        return lines[idx]

    def _judge(self, t, a, b):
        schema = {"type": "object", "properties": {
            "communication": {"type": "integer"}, "values": {"type": "integer"}, "summary": {"type": "string"}},
            "required": ["communication", "values", "summary"]}
        na, nb = a["prefs"]["name"], b["prefs"]["name"]
        out = self.llm.json([
            {"role": "system", "content": "You are a careful, kind matchmaker. You read the first chat between two people on a dating app and rate it honestly. Use the full 0-100 range."},
            {"role": "user", "content": f"{self._transcript(t)}\n\nRate from 0 to 100:\n- communication: how naturally {na} and {nb} talk to each other\n- values: how well what they care about lines up\nAlso write summary: 1-2 honest, warm sentences on whether {na} and {nb} would feel comfortable meeting. Return JSON."},
        ], schema, label="Reading the chat to score it", max_tokens=160)
        try:
            if out:
                c, v = int(out["communication"]), int(out["values"])
                if 0 <= c <= 100 and 0 <= v <= 100:
                    return {"communication": c, "values": v, "summary": clean_line(str(out.get("summary", "")), 260)}
        except (KeyError, TypeError, ValueError):
            pass
        return None

    def _summary_fallback(self, total, a, b):
        na, nb = a["prefs"]["name"], b["prefs"]["name"]
        if total >= 80:
            return f"{na} and {nb} line up well on pace and values. A calm first meet should feel natural."
        if total >= MIN_SCORE:
            return f"{na} and {nb} have real common ground, plus a difference or two worth talking about."
        return f"{na} and {nb} don't line up strongly right now."

    def _meet_why(self, t, a, b, meet):
        out = self.llm.chat([
            {"role": "system", "content": "You write short, warm, honest notes for a dating app. No emojis."},
            {"role": "user", "content": f"Their first chat:\n{self._transcript(t)}\n\nSuggested first meet: {meet['activity']} at {meet['venue']}, {meet['time']} ({meet['duration']}).\nIn 1-2 sentences, explain why this plan should feel comfortable for {a['prefs']['name']} and {b['prefs']['name']}, using details from their chat."},
        ], label="Explaining the meetup plan", temperature=0.6, max_tokens=90)
        return clean_line(out, 300) if out else None

    # ------------------------------------------------------------ what's worth talking about
    OPEN_ASKS = [  # (area, what their twin couldn't say, a question to ask in person)
        ("pace", "How fast {n} opens up", "Are you someone who opens up fast, or does it take a few chats?"),
        ("lifestyle", "What {n}'s weeks look like", "What does a normal week look like for you?"),
        ("goal", "What {n} is hoping for here", "What are you hoping to find here?"),
        ("values", "What matters most to {n}", "What matters most to you when you're getting close to someone?"),
        ("interests", "What {n} does for fun", "What does a perfect free afternoon look like for you?"),
    ]
    OWN_GAPS = [("my_pace", "how fast you open up"), ("work", "your weekly rhythm"), ("goal", "what you're hoping for"),
                ("values", "what matters most to you"), ("interests", "what you do for fun")]

    def talking_points(self, me, o):
        """The twins' real output: what they couldn't answer for each other and the differences worth a real conversation.
        Built from what `o` actually answered and shares, from `me`'s point of view."""
        n, po, sho = o["prefs"]["name"], o["prefs"], o["agent"]["share"]
        d = distance(me["prefs"]["location"], po["location"])
        sub, sh = self.subscores(me, o, d)
        unk = set(sh["unknown"])
        hidden = {
            "pace": not (sho.get("pace") and self._known(o, "my_pace")),
            "lifestyle": not (sho.get("lifestyle") and self._known(o, "work")),
            "goal": not (sho.get("looking_for") and self._known(o, "goal")),
            "values": not (sho.get("looking_for") and po.get("values")),
            "interests": not (sho.get("interests") and po.get("interests")),
        }
        kept = {AREA_OF_KEY[k] for k in o.get("in_person", []) if k in AREA_OF_KEY}
        open_ = [{"text": t.format(n=n) + (f" ({n} would rather tell you in person)" if area in kept else ""), "ask": q}
                 for area, t, q in self.OPEN_ASKS if hidden[area]]
        diff = []
        if sub["pace"] < 62 and "pace" not in unk and not hidden["pace"]:
            diff.append({"text": "You open up at different speeds", "short": "how fast you each open up", "ask": "What helps you feel comfortable with someone new?"})
        if sub["lifestyle"] < 62 and "lifestyle" not in unk and not hidden["lifestyle"]:
            diff.append({"text": f"Different weeks: about {me['prefs']['work_hours']} vs {po['work_hours']} hours of work", "short": "your different weeks",
                         "ask": "What does a good weeknight look like for you?"})
        if self._known(me, "goal") and not hidden["goal"] and me["prefs"]["goal"] != po["goal"]:
            theirs = GOALS[po["goal"]].lower()
            diff.append({"text": f"Different hopes: {GOALS[me['prefs']['goal']].lower()} vs {theirs}", "short": "what you each hope for",
                         "ask": f"What would \u2018{theirs}\u2019 look like for you?"})
        if sub["interests"] < 50 and "interests" not in unk:
            diff.append({"text": "Few shared hobbies", "short": "what you each love doing", "ask": "What's something you'd love to show someone?"})
        if sub["logistics"] < 55:
            diff.append({"text": f"{d} mi apart", "short": "where to meet in between", "ask": "Which part of town do you like spending time in?"})
        story = po.get("story") if sho.get("looking_for") and self._known(o, "story") else ""
        if story and not sho.get("story", True):  # kept for in person: a reason to meet, not a secret
            story = ""
            open_.insert(0, {"text": f"A story {n} would rather tell you in person", "ask": "Is there a story you'd want to tell me in person?"})
        return {
            "diff": diff[:2], "open": open_[:3],
            "story": {"text": story, "ask": f"Ask {n} about this one."} if story else None,
            "own_gaps": [label for key, label in self.OWN_GAPS
                         if not self._known(me, key) and key not in me.get("in_person", [])],
        }

    @staticmethod
    def first_point(pts):
        if pts["diff"]:
            return "Talk about: " + pts["diff"][0]["short"]
        if pts["open"]:
            return "Ask about: " + pts["open"][0]["text"][0].lower() + pts["open"][0]["text"][1:]
        return None

    @staticmethod
    def asks(pts):
        return [x["ask"] for x in pts["diff"] + pts["open"]][:3]

    # ------------------------------------------------------------ views
    def job(self, uid):
        j = self.jobs.get(uid)
        if not j or (not j.get("running") and j.get("day") != self.day()):  # yesterday's "had 2 first chats" is stale
            return {"running": False, "text": "", "done": 0, "total": 0, "live": None}
        return j

    def _met_recently(self, uid, run):
        """How many people who fit were left out of a run only because the twin had talked to them recently."""
        me = self.user(uid)
        day = next((d for d, r in self.db["runs"].get(uid, {}).items() if r is run), self.day())
        today = datetime.date.fromisoformat(day)
        recent = {self.other_of(t, uid) for t in self.db["talks"].values()
                  if uid in (t["a"], t["b"]) and t["day"] != day and t["status"] != "passed"
                  and (t["id"] in self.db["decisions"] or (today - datetime.date.fromisoformat(t["day"])).days < REVISIT_DAYS)}
        return sum(1 for o in recent if o in self.db["users"] and self.hard_filter(
            me, self.user(o), distance(me["prefs"]["location"], self.user(o)["prefs"]["location"])) is None)

    def empty_reason(self, uid, run):
        """Why Today has no picks, so the page says the true thing: met everyone who fits, nobody fit well, or
        nobody in range. Also the first day an earlier, undecided chat partner can come back."""
        if not run or run["status"] != "done" or run["suggested"]:
            return None, None
        done = [t for t in (self.db["talks"].get(x) for x in run["talks"]) if t and t["status"] == "done"]
        if done:
            return "no_strong_fit", None
        met = run.get("met_recently")
        if met is None:  # a run from before this field existed: work it out now
            met = self._met_recently(uid, run)
        if not met:
            return "nobody_in_range", None
        days = [datetime.date.fromisoformat(t["day"]) + datetime.timedelta(days=REVISIT_DAYS)
                for t in self.db["talks"].values()
                if uid in (t["a"], t["b"]) and t["status"] == "done" and t["id"] not in self.db["decisions"]]
        back = min(days) if days else None
        return "met_everyone", (back.strftime("%A, %b %-d") if back else None)

    def talk_view(self, uid, tid):
        t = self.db["talks"].get(tid)
        if not t or uid not in (t["a"], t["b"]):
            raise KeyError("Chat not found")
        mine = "a" if t["a"] == uid else "b"
        me, other = self.user(uid), self.user(self.other_of(t, uid))
        d = distance(me["prefs"]["location"], other["prefs"]["location"])
        meet = None
        if t["meetup"]:
            m = dict(t["meetup"])
            m["from_you"] = m["dist_a"] if mine == "a" else m["dist_b"]
            m["from_them"] = m["dist_b"] if mine == "a" else m["dist_a"]
            meet = m
        return {
            "id": tid, "status": t["status"], "reason": SOFT_REASONS.get(t["reason"], t["reason"]), "day": t["day"],
            "me": {"name": me["prefs"]["name"], "initial": me["prefs"]["name"][0], "color": color_for(uid)},
            "messages": [{"mine": m["from"] == mine, "text": m["text"], "tag": m["tag"]} for m in t["messages"]],
            "typing": None if not t["typing"] else ("mine" if t["typing"] == mine else "theirs"),
            "total_messages": TALK_LEN, "live_score": t["live_score"], "score": t["score"],
            "topic_labels": TOPIC_LABELS, "weights": WEIGHTS,
            "covered": [m["tag"]["topic"] for m in t["messages"] if m.get("tag")],
            "person": self.person_card(other, d), "suggested": uid in t["suggested_to"],
            "meetup": meet, "decision": self.decision_state(uid, tid),
            "points": self.talking_points(me, other) if t["status"] == "done" else None,
            "my_checkin": self.my_checkin(uid, tid),
        }

    def talks_list(self, uid):
        out = []
        for t in self.db["talks"].values():
            if uid not in (t["a"], t["b"]):
                continue
            o = self.user(self.other_of(t, uid))
            status = "suggested" if uid in t["suggested_to"] else t["status"]
            reason = SOFT_REASONS.get(t["reason"], t["reason"])
            last = t["messages"][-1]["text"] if t["messages"] else reason
            score = (t["score"] or {}).get("total") or t["live_score"]
            out.append({
                "id": t["id"], "pid": o["id"], "day": t["day"], "status": status, "reason": reason,
                "name": o["prefs"]["name"], "initial": o["prefs"]["name"][0], "color": color_for(o["id"]),
                "score": score, "last": last, "messages": len(t["messages"]), "created": t["created"],
                "fit": status == "suggested" or (status == "done" and (score or 0) >= GOOD_FIT),
            })
        # best matches first; a chat that's live right now goes on top
        out.sort(key=lambda x: (x["status"] == "live", x["score"] or -1, x["day"], x["created"]), reverse=True)
        return out

    def today_view(self, uid):
        u = self.user(uid)
        day = self.day()
        run = self.db["runs"].get(uid, {}).get(day)
        cards = []
        if run:
            for tid in run["suggested"]:
                v = self.talk_view(uid, tid)
                cards.append({"talk": tid, "person": v["person"], "score": v["score"]["total"],
                              "why": v["score"]["why"], "meetup": v["meetup"], "decision": v["decision"],
                              "point": self.first_point(v["points"]) if v["points"] else None,
                              "not_yet": bool(self.db["talks"][tid].get("not_yet")), "topic": self.db["talks"][tid].get("topic")})
        talks = [self.db["talks"][x] for x in (run or {}).get("talks", [])]
        job = self.job(uid)
        live = None
        if job.get("live") and job["live"] in self.db["talks"]:
            t = self.db["talks"][job["live"]]
            o = self.user(self.other_of(t, uid))
            mine = "a" if t["a"] == uid else "b"
            live = {"talk": t["id"], "name": o["prefs"]["name"], "initial": o["prefs"]["name"][0],
                    "color": color_for(o["id"]), "n": len(t["messages"]), "total": TALK_LEN,
                    "typing": bool(t["typing"]),
                    "lines": [{"mine": m["from"] == mine, "text": m["text"]} for m in t["messages"][-2:]]}
        return {
            "day": self.day_label(), "ready": self.ready(u), "paused": u["settings"].get("paused"),
            "daily_count": u["settings"].get("daily_count", 2), "run": run["status"] if run else None,
            "job": job, "live": live, "cards": cards, "me": {"name": u["prefs"].get("name"), "color": color_for(uid)},
            "questions": self.twin_questions(uid) if run and run["status"] == "done" else [],
            "empty": dict(zip(("reason", "back_on"), self.empty_reason(uid, run))),
            "stats": {"talked": sum(1 for t in talks if t["status"] in ("done", "live")),
                      "passed": sum(1 for t in talks if t["status"] == "passed")},
        }

    # ------------------------------------------------------------ meetup + decisions
    def choose_meetup(self, uid, tid, venue=None, when=None):
        t = self.db["talks"][tid]
        if uid not in (t["a"], t["b"]) or not t["meetup"]:
            raise KeyError("No meetup plan")
        a, b = self.user(t["a"]), self.user(t["b"])
        d = distance(a["prefs"]["location"], b["prefs"]["location"])
        m = self.plan_meetup(a, b, d, venue_name=venue or t["meetup"]["venue"], time_choice=when or t["meetup"]["time"])
        if m["venue"] == t["meetup"]["venue"]:
            m["why_ai"] = t["meetup"].get("why_ai")
        with self.s.lock:
            t["meetup"] = m
            self.s.save()
        return self.talk_view(uid, tid)

    def decide(self, uid, tid, choice):
        if choice not in ("meet", "chat", "no"):
            raise ValueError("Unknown choice")
        t = self.db["talks"].get(tid)
        if not t or uid not in (t["a"], t["b"]):
            raise KeyError("Chat not found")
        other = self.user(self.other_of(t, uid))
        with self.s.lock:
            dec = self.db["decisions"].setdefault(tid, {})
            dec[uid] = {"choice": choice, "at": now()}
            if other.get("bot") and other["id"] not in dec and choice != "no":
                yes = (t["score"] or {}).get("total", 0) >= 66
                dec[other["id"]] = {"choice": "meet" if yes else "no", "at": now() + 8, "bot": True}
            self.s.save()
        return self.decision_state(uid, tid)

    def decision_state(self, uid, tid):
        t = self.db["talks"][tid]
        dec = self.db["decisions"].get(tid, {})
        if self.blocked(t["a"], t["b"]):
            return {"state": "closed", "mine": (dec.get(uid) or {}).get("choice")}
        mine, theirs = dec.get(uid), dec.get(self.other_of(t, uid))
        if theirs and theirs["at"] > now():
            theirs = None
        if not mine:
            return {"state": "undecided"}
        if mine["choice"] == "no":
            return {"state": "you_passed", "mine": "no"}
        if theirs and theirs["choice"] in ("meet", "chat"):
            return {"state": "mutual", "mine": mine["choice"], "theirs": theirs["choice"]}
        # Nobody is ever told "no". A yes that isn't mutual looks the same whether they said no or never answered:
        # "sent" while the pick's day lasts, then "closed" quietly.
        return {"state": "closed" if t["day"] < self.day() else "sent", "mine": mine["choice"]}

    def matches(self, uid):
        out = {"mutual": [], "sent": [], "past": []}
        again = {c["talk"]: c["again"] for c in self.db["checkins"] if c["uid"] == uid}  # later check-ins overwrite earlier
        for tid, dec in self.db["decisions"].items():
            if uid not in dec or tid not in self.db["talks"]:
                continue
            t = self.db["talks"][tid]
            st = self.decision_state(uid, tid)
            o = self.user(self.other_of(t, uid))
            row = {"talk": tid, "name": o["prefs"]["name"], "initial": o["prefs"]["name"][0], "color": color_for(o["id"]),
                   "state": st["state"], "meetup": t["meetup"], "checked_in": again.get(tid)}
            # After meeting, "yes" and "maybe" keep the person in reach (chat stays one tap away); only "no" moves to Past.
            if st["state"] == "mutual" and again.get(tid) != "no":
                out["mutual"].append(row)
            elif st["state"] == "sent":
                out["sent"].append(row)
            else:
                out["past"].append(row)
        return out

    # ------------------------------------------------------------ safety: block and report
    def blocked(self, a_id, b_id):
        return b_id in self.user(a_id).get("blocked", []) or a_id in self.user(b_id).get("blocked", [])

    def block(self, uid, tid, reason=None):
        """Block (and optionally report) the other person in a chat. They're never matched again, and for both
        sides the chat simply closes, like any quiet ending: nobody is told they were blocked."""
        t = self.db["talks"].get(tid)
        if not t or uid not in (t["a"], t["b"]):
            raise KeyError("Chat not found")
        other = self.other_of(t, uid)
        with self.s.lock:
            u = self.user(uid)
            if other not in u.setdefault("blocked", []):
                u["blocked"].append(other)
            if reason in REPORT_REASONS:
                self.db["reports"].append({"by": uid, "about": other, "talk": tid, "reason": reason, "at": now()})
            self.s.save()
        return {"ok": True, "reported": reason in REPORT_REASONS}

    # ------------------------------------------------------------ your data: export and delete
    def export_user(self, uid):
        """Everything stored about this person, and nothing private about anyone else: no one else's decisions,
        check-ins or reports (an export must never reveal a "no" the app hides)."""
        u = self.user(uid)
        mine = {tid: t for tid, t in self.db["talks"].items() if uid in (t["a"], t["b"])}
        return {
            "exported_at": now(), "id": uid,
            "profile": {k: u.get(k) for k in ("prefs", "onboarding", "agent", "settings", "learned", "in_person", "blocked")},
            "twin_chats": [{"id": tid, "day": t["day"], "with": self.user(self.other_of(t, uid))["prefs"]["name"],
                            "status": t["status"], "messages": [m["text"] for m in t["messages"]], "meetup": t.get("meetup")}
                           for tid, t in mine.items()],
            "my_decisions": {tid: d[uid] for tid, d in self.db["decisions"].items() if uid in d and tid in mine},
            "chats": {tid: [{"from_me": m["uid"] == uid, "text": m["text"], "at": m["at"]} for m in msgs]
                      for tid, msgs in self.db["chats"].items() if tid in mine},
            "my_checkins": [c for c in self.db["checkins"] if c["uid"] == uid],
            "my_ai_chat": self.db["ai_chats"].get(uid, []),
            "my_reports": [r for r in self.db["reports"] if r["by"] == uid],
        }

    def delete_user(self, uid):
        """Delete a person and everything about them. Safety reports stay for review."""
        u = self.user(uid)
        if u.get("bot") or uid == "demo_alex":
            raise ValueError("This is a demo profile. Use Reset demo data instead.")
        if any(j.get("running") for j in self.jobs.values()):
            raise ValueError("Twins are mid-chat right now. Try again in a minute.")
        with self.s.lock:
            gone = {tid for tid, t in self.db["talks"].items() if uid in (t["a"], t["b"])}
            for tid in gone:
                for key in ("talks", "decisions", "chats"):
                    self.db[key].pop(tid, None)
            self.db["checkins"] = [c for c in self.db["checkins"] if c["uid"] != uid and c["talk"] not in gone]
            self.db["ai_chats"].pop(uid, None)
            self.db["runs"].pop(uid, None)
            for runs in self.db["runs"].values():
                for run in runs.values():
                    run["talks"] = [x for x in run["talks"] if x not in gone]
                    run["suggested"] = [x for x in run["suggested"] if x not in gone]
            for o in self.db["users"].values():
                if uid in o.get("blocked", []):
                    o["blocked"].remove(uid)
            del self.db["users"][uid]
            self.jobs.pop(uid, None)
            self.s.save()
        return {"ok": True}

    # ------------------------------------------------------------ questions the twin couldn't answer
    def twin_questions(self, uid):
        """Topics that came up in today's chats that the twin couldn't speak to, because the person never shared them.
        The person can answer (the twin learns) or keep it for in person (the asking stops)."""
        u = self.user(uid)
        run = self.db["runs"].get(uid, {}).get(self.day()) or {}
        names = [self.user(self.other_of(self.db["talks"][x], uid))["prefs"]["name"] for x in run.get("talks", [])
                 if x in self.db["talks"] and self.db["talks"][x]["status"] == "done"]
        if not names:
            return []
        kept = set(u.get("in_person", []))
        return [{"key": k, "label": label, "with": names[:3]} for k, label in ASK_KEYS.items()
                if not self._known(u, k) and k not in kept]

    def keep_in_person(self, uid, key):
        if key not in ASK_KEYS:
            raise ValueError("Unknown question")
        u = self.user(uid)
        with self.s.lock:
            if key not in u.setdefault("in_person", []):
                u["in_person"].append(key)
            self.s.save()
        return {"questions": self.twin_questions(uid)}

    # ------------------------------------------------------------ human chat (after a mutual yes)
    def chat_view(self, uid, tid):
        v = self.talk_view(uid, tid)
        msgs = self.db["chats"].get(tid, [])
        return {"talk": tid, "person": v["person"], "meetup": v["meetup"], "decision": v["decision"],
                "asks": self.asks(v["points"]) if v["points"] else [], "report_reasons": REPORT_REASONS,
                "messages": [{"mine": m["uid"] == uid, "text": m["text"]} for m in msgs]}

    def chat_send(self, uid, tid, text):
        text = (text or "").strip()[:600]
        if self.decision_state(uid, tid)["state"] != "mutual":
            raise ValueError("Chat opens once you both say yes.")
        t = self.db["talks"][tid]
        other = self.user(self.other_of(t, uid))
        with self.s.lock:
            self.db["chats"].setdefault(tid, []).append({"uid": uid, "text": text, "at": now()})
            self.s.save()
        if other.get("bot"):
            reply = self._bot_reply(uid, other, t)
            with self.s.lock:
                self.db["chats"][tid].append({"uid": other["id"], "text": reply, "at": now()})
                self.s.save()
        return self.chat_view(uid, tid)

    def _bot_reply(self, uid, bot, t):
        me = self.user(uid)
        p = bot["prefs"]
        m = t["meetup"] or {}
        style = STYLES.get(p.get("style") or "warm", STYLES["warm"])[1]
        system = (
            f"You are {p['name']}, texting {me['prefs']['name']}, a new mutual match on a dating app. "
            "About you:\n- " + "\n- ".join(self.twin_facts(bot)) +
            f"\nYour texting style: {style}. "
            f"You planned to meet: {m.get('activity', 'coffee')} at {m.get('venue', 'a cafe')}, {m.get('time', 'this weekend')}. "
            "Reply like a real text message: 1-2 short sentences. Never say you are an AI. "
            "Reply in the same language the other person writes in."
        )
        msgs = [{"role": "system", "content": system}]
        for x in self.db["chats"].get(t["id"], [])[-12:]:
            msgs.append({"role": "assistant" if x["uid"] == bot["id"] else "user", "content": x["text"]})
        for _ in range(2):  # regenerate once if the reply breaks character or runs long
            out = self.llm.chat(msgs, label=f"{p['name']} is typing", temperature=0.8, max_tokens=80, task="twin")
            out = clean_line(out, 280) if out else None
            if out and not re.search(r"\b(as an ai|language model|assistant|chatbot|digital twin)\b", out.lower()) and len(out.split()) <= 60:
                return out
        return f"Hi! Nice to hear from you. {m.get('venue', 'That place')} sounds good to me."

    def opener(self, uid, tid):
        t = self.db["talks"][tid]
        me, o = self.user(uid), self.user(self.other_of(t, uid))
        d = distance(me["prefs"]["location"], o["prefs"]["location"])
        _, sh = self.subscores(me, o, d)
        interest = (sh["interests"] or o["prefs"].get("interests") or ["weekends"])[0]
        ask = (self.asks(self.talking_points(me, o)) or [f"What's a favorite {interest} spot you'd recommend?"])[0]
        m = t["meetup"] or {}
        out = self.llm.chat([
            {"role": "system", "content": "You help people write a first message on a dating app. Friendly, low-pressure, specific. No emojis, no pickup lines."},
            {"role": "user", "content": f"Write one opening message from {me['prefs']['name']} to {o['prefs']['name']}. It should ask this, in their own words: {ask} Their planned first meet: {m.get('activity', 'coffee')} at {m.get('venue', 'a cafe')}, {m.get('time', 'this weekend')}. Max 25 words. Output only the message."},
        ], label="Suggesting an opener", temperature=0.8, max_tokens=60)
        return clean_line(out, 200) if out else f"Hi {o['prefs']['name']}! Before we meet: {ask[0].lower() + ask[1:]}"

    # ------------------------------------------------------------ my AI (talk to your own twin)
    def ai_view(self, uid):
        return {"messages": self.db["ai_chats"].get(uid, []), "quick": AI_QUICK, "color": color_for(uid)}

    def ai_send(self, uid, text):
        text = (text or "").strip()[:600]
        u = self.user(uid)
        with self.s.lock:
            self.db["ai_chats"].setdefault(uid, []).append({"from": "user", "text": text})
            self.s.save()
        update = None
        if re.search(r"mile|\bmi\b|km|distance|far|age|older|younger|hour|work|pace|slow|open|neighbo|live in|moved|location|daily|suggestion|pick|update|change|actually|instead|prefer|距离|年龄|改", text.lower()):
            update = self._pref_update(u, text)
        if update:  # fixed wording, so the reply always matches what actually changed
            reply = (f"Done. {update['desc'].replace('Updated: ', '').capitalize()}. "
                     "Your twin will use this from the next round of chats. Tap Undo if that's not what you meant.")
        else:
            reply = self._ai_reply(u, text)
        msg = {"from": "ai", "text": reply}
        if update:
            msg["update"] = update["desc"]
        with self.s.lock:
            self.db["ai_chats"][uid].append(msg)
            self.s.save()
        return self.ai_view(uid)

    @staticmethod
    def _rule_updates(tl):
        """Deterministic extraction for the common, number-based changes."""
        out = {}
        m = re.search(r"(\d+(?:\.\d+)?)\s*(mi\b|miles?|km|kilomet|公里|英里)", tl)
        if m:
            v = float(m.group(1)) * (0.62 if re.match(r"km|kilomet|公里", m.group(2)) else 1)
            out["max_distance"] = round(v)
        m = re.search(r"(?<!\d)(\d{2})\s*(?:-|–|to|and|至|到)\s*(\d{2})(?!\d)", tl)
        if m and re.search(r"age|aged|older|younger|years|岁|年龄", tl):
            lo, hi = sorted([int(m.group(1)), int(m.group(2))])
            if 18 <= lo < hi <= 99:
                out["age_min"], out["age_max"] = lo, hi
        m = re.search(r"(?<!\d)([12])\s*(suggestion|match|pick|people|person|个)", tl)
        if m:
            out["daily_count"] = int(m.group(1))
        m = re.search(r"(?<!\d)(\d{1,3})\s*(hours|hrs|hr\b|小时)", tl)
        if m and re.search(r"work|job|工作|上班", tl):
            out["work_hours"] = int(m.group(1))
        for n in NEIGHBORHOODS:
            if n.lower() in tl:
                out["location"] = n
        return out

    def _pref_update(self, u, text):
        tl = text.lower()
        out = self._rule_updates(tl)
        if parse_pace_value(tl):  # pace is fuzzy, so ask the model which pace field is meant
            schema = {"type": "object", "properties": {
                "field": {"type": "string", "enum": ["my_pace", "partner_pace", "none"]},
                "pace": {"type": "integer", "enum": [1, 2, 3, 4, 5]}}, "required": ["field", "pace"]}
            got = self.llm.json([
                {"role": "system", "content": "Does this message to a dating assistant ask to change the person's OWN pace with new people (my_pace) or the pace they want in a PARTNER (partner_pace)? Pace is 1 (slow to warm up) to 5 (open right away). Use none if neither."},
                {"role": "user", "content": f"Message: {text}"},
            ], schema, label="Checking for preference changes", max_tokens=40)
            if isinstance(got, dict) and got.get("field") in ("my_pace", "partner_pace"):
                out[got["field"]] = got.get("pace")
        changes = {}
        p, s = u["prefs"], u["settings"]
        for k in ("max_distance", "age_min", "age_max", "work_hours", "daily_count"):
            v = out.get(k)
            if isinstance(v, (int, float)):
                cur = s.get(k) if k == "daily_count" else p.get(k)
                if int(v) != cur:
                    changes[k] = int(v)
        for k in ("my_pace", "partner_pace"):
            v = out.get(k)
            if isinstance(v, int) and 1 <= v <= 5 and v != p.get(k):
                changes[k] = v
        loc = out.get("location")
        if loc in NEIGHBORHOODS and loc != p.get("location"):
            changes["location"] = loc
        if "max_distance" in changes:
            changes["max_distance"] = max(1, min(50, changes["max_distance"]))
        if "daily_count" in changes and changes["daily_count"] not in (1, 2):
            del changes["daily_count"]
        if not changes:
            return None
        prev = {k: (s.get(k) if k == "daily_count" else p.get(k)) for k in changes}
        with self.s.lock:
            for k, v in changes.items():
                if k == "daily_count":
                    s[k] = v
                else:
                    p[k] = v
            if "work_hours" in changes:
                p["fast_paced"] = p["work_hours"] >= 50
            u["undo"] = prev
            self.s.save()
        names = {"max_distance": "max distance", "age_min": "youngest age", "age_max": "oldest age",
                 "work_hours": "work hours", "my_pace": "your pace", "partner_pace": "partner pace",
                 "location": "neighborhood", "daily_count": "picks per day"}

        def fmt(k, v):
            if v is None:
                return "–"
            if k in ("my_pace", "partner_pace"):
                return PACE_LABELS[v - 1]
            return f"{v} mi" if k == "max_distance" else str(v)
        desc = "Updated: " + "; ".join(f"{names[k]} {fmt(k, prev[k])} → {fmt(k, v)}" for k, v in changes.items())
        return {"desc": desc, "changes": changes}

    def ai_undo(self, uid):
        u = self.user(uid)
        prev = u.get("undo")
        if not prev:
            return self.ai_view(uid)
        with self.s.lock:
            for k, v in prev.items():
                if k == "daily_count":
                    u["settings"][k] = v
                else:
                    u["prefs"][k] = v
            u["undo"] = None
            self.db["ai_chats"].setdefault(uid, []).append({"from": "ai", "text": "Done. I put your preferences back the way they were.", "update": "Undone"})
            self.s.save()
        return self.ai_view(uid)

    def _ai_reply(self, u, text):
        uid = u["id"]
        p = u["prefs"]
        today = self.today_view(uid)
        sug = []
        for c in today["cards"]:
            m = c["meetup"] or {}
            v = self.db["talks"][c["talk"]]["score"]
            sug.append(f"- {c['person']['name']}, {c['person']['age']}, {c['person']['distance']} mi away, match {c['score']}%. "
                       f"Why: {'; '.join(v['why'])}. Worth talking about: {'; '.join(v['diff']) or 'nothing major'}. "
                       f"Suggested meet: {m.get('activity')} at {m.get('venue')}, {m.get('time')}.")
        system = (
            f"You are {p.get('name')}'s digital twin and personal dating assistant. You chat with other people's twins for "
            f"{p.get('name')} and suggest only 1-2 people a day. Your goal is to help {p.get('name')} start a relationship "
            f"comfortably, not fast. You are talking directly to {p.get('name')}: always call them 'you', never by name in the third person. "
            "Be warm, honest and brief (max 80 words). Reply in the same language the user writes in. "
            "Never make up people or facts. Preference changes apply from the next daily round; you cannot re-run matching yourself. "
            "If you can't make a change, point them to the Profile page.\n\n"
            f"What you know about {p.get('name')}:\n- " + "\n- ".join(f"{k}: {v}" for k, v in learned_list(p)) +
            f"\n\nToday's picks ({today['day']}):\n" + ("\n".join(sug) if sug else "- None yet today.") +
            f"\nFirst chats today: {today['stats']['talked']}, passed early: {today['stats']['passed']}."
        )
        msgs = [{"role": "system", "content": system}]
        for m in self.db["ai_chats"].get(uid, [])[-10:]:
            msgs.append({"role": "user" if m["from"] == "user" else "assistant", "content": m["text"]})
        out = self.llm.chat(msgs, label="Your twin is replying", temperature=0.7, max_tokens=180)
        if out:
            return clean_line(out, 700)
        if today["cards"]:
            c = today["cards"][0]
            return f"Today I picked {c['person']['name']} ({c['score']}%): {', '.join(c['why']).lower()}. The local model is offline, so I can only give short answers right now."
        return "The local model is offline right now, so I can only give short answers. Your picks will show on Today."

    # ------------------------------------------------------------ check-in
    # Private: a check-in is never shown to the other person, and its notes never reach what a twin says to anyone.
    # "maybe" means "I need to know more", so it can be updated later; the latest answer for a meet wins.
    def checkin(self, uid, tid, comfort, again, expect, note):
        t = self.db["talks"].get(tid)
        if not t or uid not in (t["a"], t["b"]):
            raise KeyError("Chat not found")
        comfort = max(1, min(5, int(comfort)))
        again = again if again in AGAIN else "maybe"
        expect = expect if expect in EXPECT else None
        u = self.user(uid)
        name = self.user(self.other_of(t, uid))["prefs"]["name"]
        venue = (t["meetup"] or {}).get("activity", "the meetup").lower()
        notes = []
        if comfort <= 2:
            notes.append(f"Felt uneasy at {venue}; prefers quieter, shorter first meets.")
        elif comfort >= 4:
            notes.append(f"Felt comfortable with {venue} as a first meet.")
        if again == "yes":
            notes.append(f"Would like to see {name} again.")
        elif again == "maybe":
            notes.append(f"Wants to get to know {name} more before deciding.")
        if expect == "different":
            notes.append(f"{name} felt different in person than the twins' chat suggested.")
        with self.s.lock:
            old = [c for c in self.db["checkins"] if c["uid"] == uid and c["talk"] == tid]
            stale = {n for c in old for n in c.get("notes", [])}  # an updated answer replaces what the old one taught
            self.db["checkins"] = [c for c in self.db["checkins"] if c not in old]
            self.db["checkins"].append({"uid": uid, "talk": tid, "comfort": comfort, "again": again, "expect": expect,
                                        "note": str(note or "")[:300], "notes": notes, "at": now()})
            u["learned"] = [n for n in u["learned"] if n not in stale] + [n for n in notes if n not in u["learned"]]
            self.s.save()
        return {"ok": True, "again": again, "learned": notes}

    def my_checkin(self, uid, tid):
        """The asker's own latest check-in for a meet. The other person's answer is never returned."""
        mine = [c for c in self.db["checkins"] if c["uid"] == uid and c["talk"] == tid]
        return mine[-1] if mine else None
