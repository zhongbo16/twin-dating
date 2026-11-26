"""Synthetic training personas. Never overlaps with the 21 demo personas, which are kept for the eval."""
import random
import sys
import os

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
from world import GOALS, MEET_STYLES, NEIGHBORHOODS, STYLES, VALUES, BOT_ROWS  # noqa: E402

DEMO_NAMES = {r[1] for r in BOT_ROWS} | {"Alex"}
NAMES = [n for n in """Aaliyah Abel Adrian Aiko Alma Amara Amir Anika Arjun Asha Ava Bea Ben Bianca Caleb Camila Carmen Cass
Celine Chen Chloe Cleo Colin Dana Dario Dev Diego Eli Elena Emeka Emil Erin Esme Ezra Farah Felix Fiona Gabe Gemma Gia Hana
Harper Hugo Imani Ines Iris Isaac Jada Jae Jasper Javi Jin June Kaia Kamal Keiko Kian Kira Lara Lars Laila Lina Logan Luca
Luis Lydia Mae Malik Mara Marco Mateo Mei Mila Milo Mina Nadia Nate Neil Noa Nora Omar Oona Oscar Paloma Pia Quinn Rafa Rami
Reese Remy Rosa Ruby Rumi Sade Sana Santi Sasha Selin Seth Shay Simone Sol Sora Tara Teo Tess Theo Uma Vera Vik Wren Yara
Yuki Yusuf Zain Zara Zeke Juno Arlo Noor Tomas Leila Rhea Idris Mira Kenji Aditi Bruno Lucia""".split() if n not in DEMO_NAMES]

JOBS = """nurse, graphic designer, high school teacher, sous chef, software engineer, physical therapist, architect, barista and roaster,
accountant, veterinary tech, museum curator, electrician, data scientist, librarian, social worker, pharmacist, UX researcher,
carpenter, marketing manager, dental hygienist, paramedic, film editor, landscape gardener, translator, product manager,
music teacher, bike mechanic, lab technician, journalist, florist, city planner, yoga instructor, radio producer, baker,
physician assistant, sound engineer, bookseller, speech therapist, park ranger, interior designer, real estate agent,
event photographer, tattoo artist, airline pilot, nonprofit organizer, ceramicist, copy editor, firefighter, game designer,
optometrist, startup founder, sommelier, kindergarten teacher, climbing coach, research scientist, tailor""".replace("\n", " ").split(", ")

INTERESTS = """coffee, bookstores, hiking, indie films, cooking, running, jazz, climbing, live music, travel, photography, museums,
gardening, board games, tea, sailing, podcasts, art, thrifting, yoga, chess, cycling, history, wine bars, reading, surfing,
festivals, dancing, baking, volunteering, poetry, cats, dogs, piano, pottery, fishing, nightlife, trail running, swimming,
farmers markets, sketching, vinyl records, karaoke, camping, birdwatching, puzzles, tennis, salsa, ramen spots, comedy shows,
journaling, kayaking, video games, knitting, astronomy, rock concerts, street food, Sunday brunch, skateboarding, theater,
sci-fi novels, gym, meditation, road trips, crosswords, cooking classes, open mic nights, bouldering""".replace("\n", " ").split(", ")

DEEP = ["interests", "values", "my_pace", "partner_pace", "work", "goal", "first_meet", "story", "style"]


def skeleton(rng, uid):
    gender = rng.choices(["woman", "man", "nonbinary"], weights=[45, 45, 10])[0]
    if gender == "nonbinary":
        seeking = rng.choice([["woman", "man", "nonbinary"], ["woman", "nonbinary"], ["man", "nonbinary"]])
    else:
        other = "man" if gender == "woman" else "woman"
        seeking = rng.choices([[other], [gender], [other, gender], ["woman", "man", "nonbinary"]], weights=[60, 18, 12, 10])[0]
    age = rng.randint(22, 45)
    pace = rng.choices([1, 2, 3, 4, 5], weights=[15, 30, 25, 20, 10])[0]
    hours = rng.choice([20, 25, 30, 32, 35, 38, 40, 42, 45, 48, 50, 52, 55, 60, 65])
    return {
        "id": uid, "bot": True, "demo": False, "created": 0,
        "prefs": {
            "name": rng.choice(NAMES), "age": age, "gender": gender, "seeking": seeking,
            "location": rng.choice(list(NEIGHBORHOODS)), "max_distance": rng.choice([5, 8, 10, 15]),
            "age_min": max(18, age - rng.randint(3, 7)), "age_max": age + rng.randint(3, 8),
            "my_pace": pace, "partner_pace": max(1, min(5, pace + rng.choice([-1, 0, 0, 1]))),
            "work_hours": hours, "fast_paced": hours >= 50,
            "interests": rng.sample(INTERESTS, rng.randint(2, 4)), "values": rng.sample(VALUES, rng.randint(2, 3)),
            "first_meet": rng.sample(list(MEET_STYLES), rng.randint(1, 2)), "goal": rng.choice(list(GOALS)),
            "style": rng.choice(list(STYLES)), "job": rng.choice(JOBS), "story": "", "about": "",
        },
        "agent": {"look": "A", "share": {"pace": True, "lifestyle": True, "interests": True, "looking_for": True, "neighborhood": True}},
        "onboarding": {"step": 99, "messages": [], "done": True, "answered": ["all"]},
        "settings": {"daily_count": 2, "paused": False},
        "learned": [],
    }


def make_partial(rng, u):
    """About 30% of personas skipped some questions or hide some facts, so the twin learns not to invent them."""
    p = u["prefs"]
    if rng.random() < 0.3:
        skipped = rng.sample(DEEP, rng.randint(1, 4))
        u["onboarding"]["answered"] = ["name_age", "gender", "location", "max_distance", "age_range"] + [k for k in DEEP if k not in skipped]
        defaults = {"interests": [], "values": [], "story": "", "style": "warm"}
        for k in skipped:
            if k in defaults:
                p[k] = defaults[k]
        if "my_pace" in skipped:
            p["my_pace"] = 3
        if "work" in skipped:
            p["work_hours"], p["fast_paced"] = 40, False
        if "job" in p and rng.random() < 0.5:
            p["job"] = None
    if rng.random() < 0.2:
        for k in rng.sample(["pace", "lifestyle", "neighborhood", "looking_for"], rng.randint(1, 2)):
            u["agent"]["share"][k] = False
    return u


def compatible(a, b):
    pa, pb = a["prefs"], b["prefs"]
    return (pb["gender"] in pa["seeking"] and pa["gender"] in pb["seeking"]
            and abs(pa["age"] - pb["age"]) <= 8 and pa["name"] != pb["name"])
