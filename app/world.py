"""Fictional city, venues and demo profiles for the prototype.

Everything here is made up. Distances are in miles on a simple x/y map.
"""
import hashlib
import math

NEIGHBORHOODS = {
    "Downtown": (0.0, 0.0),
    "Riverside": (1.5, 2.5),
    "Old Town": (-2.0, 1.0),
    "University": (3.0, -1.5),
    "Hillcrest": (0.5, 4.5),
    "Harbor": (-3.5, -2.0),
    "Eastside": (5.0, 0.5),
    "Westpark": (-6.0, 1.5),
    "Northgate": (1.0, 9.0),
    "South Suburbs": (2.0, -14.0),
}

PACE_LABELS = ["Slow to warm up", "A bit slow", "In between", "Fairly open", "Open right away"]

GOALS = {"long_term": "Long-term relationship", "see": "See where it goes", "friends_first": "Friendship first"}

MEET_STYLES = {"coffee": "Coffee", "walk": "A walk", "culture": "Bookstore or museum", "activity": "An activity", "food": "Food market"}

GENDERS = {"woman": "Woman", "man": "Man", "nonbinary": "Nonbinary"}

VALUES = ["honesty", "kindness", "humor", "loyalty", "family", "growth", "adventure", "stability", "curiosity", "ambition", "independence", "faith"]

STYLES = {
    "dry": ("Short & dry", "short messages, dry humor, mostly lowercase, no exclamation marks"),
    "warm": ("Warm & chatty", "friendly and chatty, asks follow-up questions"),
    "energetic": ("Lots of energy", "upbeat, uses exclamation marks and the occasional emoji"),
    "thoughtful": ("Thoughtful", "sincere and thoughtful, slightly longer sentences"),
}

# Avatar colors (pairs for a soft gradient), picked deterministically per person.
PALETTE = [
    ("#FF9F0A", "#FF6A3D"), ("#30B0C7", "#3A7BD5"), ("#5E5CE6", "#8E7CF0"), ("#FF375F", "#FF7A8A"),
    ("#34C759", "#2BA88C"), ("#AF52DE", "#D17BF0"), ("#64D2FF", "#2F9BE0"), ("#FFB340", "#F7845E"),
]


def color_for(uid):
    h = int(hashlib.md5(uid.encode()).hexdigest(), 16)
    return PALETTE[h % len(PALETTE)]


# vibe: 1 = quiet, 2 = medium, 3 = lively
VENUES = [
    {"name": "Quiet Corner Coffee", "type": "coffee", "vibe": 1, "xy": (0.8, 1.2)},
    {"name": "Paper Lantern Tea House", "type": "coffee", "vibe": 1, "xy": (-1.0, 0.5)},
    {"name": "Second Chapter Bookstore", "type": "culture", "vibe": 1, "xy": (2.0, 1.0)},
    {"name": "Riverside Walk", "type": "walk", "vibe": 1, "xy": (1.2, 2.8)},
    {"name": "City Art Museum", "type": "culture", "vibe": 1, "xy": (0.0, -0.5)},
    {"name": "Saturday Farmers Market", "type": "food", "vibe": 3, "xy": (-2.5, -1.0)},
    {"name": "Old Town Coffee Roasters", "type": "coffee", "vibe": 2, "xy": (-2.0, 1.5)},
    {"name": "Hillcrest Botanical Garden", "type": "walk", "vibe": 1, "xy": (0.5, 4.0)},
    {"name": "Eastside Climbing Gym", "type": "activity", "vibe": 3, "xy": (4.5, 0.0)},
    {"name": "Harbor Night Market", "type": "food", "vibe": 3, "xy": (-3.0, -2.5)},
    {"name": "Campus Jazz Cafe", "type": "coffee", "vibe": 2, "xy": (3.0, -1.0)},
    {"name": "Northgate Trailhead", "type": "walk", "vibe": 1, "xy": (1.0, 8.0)},
    {"name": "Westpark Pottery Studio", "type": "activity", "vibe": 2, "xy": (-5.5, 1.5)},
    {"name": "South Lake Boardwalk", "type": "walk", "vibe": 1, "xy": (2.0, -12.5)},
]

INTEREST_GROUPS = {
    "outdoors": ["hik", "climb", "cycl", "bike", "run", "surf", "sail", "walk", "outdoor", "garden", "fish", "camp", "trail", "yoga"],
    "culture": ["museum", "art", "book", "read", "film", "movie", "poetry", "history", "gallery", "photo", "theat"],
    "music": ["music", "jazz", "piano", "concert", "show", "festival", "danc", "guitar", "sing"],
    "food": ["cook", "bak", "coffee", "tea", "wine", "food", "restaurant", "brunch", "market", "soup"],
    "calm": ["board game", "chess", "pottery", "knit", "craft", "cat", "volunteer", "puzzle", "podcast"],
    "social": ["travel", "nightlife", "party", "bar", "festival", "thrift"],
}


def distance(a, b):
    xa, ya = NEIGHBORHOODS.get(a, (0, 0))
    xb, yb = NEIGHBORHOODS.get(b, (0, 0))
    return round(math.hypot(xa - xb, ya - yb), 1)


ALL_SHARE = {"pace": True, "lifestyle": True, "interests": True, "looking_for": True, "neighborhood": True,
             "job": True, "story": True}


def _person(uid, bot, name, age, gender, seeking, hood, pace, partner_pace, hours, interests, first_meet,
            goal, values, style, job, story, about, max_distance=10, age_span=(5, 6)):
    return {
        "id": uid,
        "bot": bot,
        "demo": True,
        "created": 0,
        "prefs": {
            "name": name, "age": age, "gender": gender, "seeking": seeking, "location": hood,
            "max_distance": max_distance, "age_min": max(18, age - age_span[0]), "age_max": age + age_span[1],
            "my_pace": pace, "partner_pace": partner_pace, "work_hours": hours, "fast_paced": hours >= 50,
            "interests": interests, "first_meet": first_meet, "goal": goal, "values": values,
            "style": style, "job": job, "story": story, "about": about,
        },
        "agent": {"look": "A", "share": dict(ALL_SHARE)},
        "onboarding": {"step": 99, "messages": [], "done": True, "answered": ["all"]},
        "settings": {"daily_count": 2, "paused": False},
        "learned": [],
    }


# id, name, age, gender, seeking, hood, pace, partner pace, work hrs, interests, first meet, goal, values, style, job, story, about
BOT_ROWS = [
    ("bot_sam", "Sam", 28, "woman", ["man", "nonbinary"], "Riverside", 2, 2, 45, ["bookstores", "coffee", "hiking", "indie films"], ["coffee", "culture"], "long_term", ["kindness", "honesty", "curiosity"], "thoughtful", "children's book editor", "Secretly reorganizes friends' bookshelves by color, then feels guilty and puts them back.", "Quiet weekends, long walks, will judge your bookshelf kindly."),
    ("bot_jordan", "Jordan", 31, "man", ["woman"], "Old Town", 3, 3, 50, ["cooking", "running", "jazz"], ["coffee", "food"], "long_term", ["family", "loyalty", "humor"], "warm", "restaurant manager", "Hosts Sunday dinner for whoever is around; last week that was six people and a neighbor's dog.", "Cooks too much food on Sundays and shares it."),
    ("bot_maya", "Maya", 26, "woman", ["man"], "University", 4, 4, 38, ["climbing", "live music", "travel"], ["activity", "food"], "see", ["adventure", "growth", "humor"], "energetic", "marine biology grad student", "Once climbed the wrong route for an hour and decided it counted anyway.", "Happiest halfway up a climbing wall."),
    ("bot_leo", "Leo", 30, "man", ["woman", "nonbinary"], "Downtown", 2, 2, 55, ["photography", "coffee", "museums"], ["coffee", "culture"], "long_term", ["honesty", "stability", "kindness"], "dry", "architect", "Walks the same route every Saturday and photographs the same tree each week.", "Busy weekdays, slow Saturdays with a camera."),
    ("bot_priya", "Priya", 33, "woman", ["woman"], "Hillcrest", 2, 3, 42, ["gardening", "board games", "tea"], ["walk", "coffee"], "long_term", ["kindness", "family", "stability"], "warm", "pharmacist", "Grows tomatoes on a tiny balcony and names each plant after a board game.", "Will teach you a board game whether you like it or not."),
    ("bot_chris", "Chris", 29, "man", ["man"], "Harbor", 4, 3, 48, ["sailing", "cooking", "podcasts"], ["food", "walk"], "see", ["adventure", "humor", "independence"], "energetic", "data analyst", "Learned to sail from videos and has only capsized twice.", "Weekend sailor, weekday spreadsheet person."),
    ("bot_riley", "Riley", 27, "nonbinary", ["woman", "man", "nonbinary"], "Eastside", 3, 2, 35, ["art", "thrifting", "yoga"], ["culture", "walk"], "friends_first", ["kindness", "curiosity", "growth"], "thoughtful", "art teacher", "Finds notes in the pockets of vintage jackets and returns them to the shop.", "Likes slow mornings and vintage shops."),
    ("bot_ethan", "Ethan", 34, "man", ["woman"], "Westpark", 1, 2, 60, ["chess", "cycling", "history"], ["coffee", "walk"], "long_term", ["loyalty", "stability", "honesty"], "dry", "accountant", "Plays one very slow chess game by mail with an old friend. They're on move 31.", "Quiet at first, very loyal once comfortable."),
    ("bot_nina", "Nina", 30, "woman", ["man", "woman"], "Downtown", 3, 3, 46, ["museums", "wine bars", "reading"], ["culture", "coffee"], "long_term", ["curiosity", "honesty", "growth"], "warm", "museum educator", "Gives friends unofficial museum tours that always end at the same painting.", "Museum on Saturday, book on Sunday."),
    ("bot_kai", "Kai", 25, "man", ["woman", "nonbinary"], "Riverside", 5, 4, 32, ["surfing", "festivals", "dancing"], ["activity", "food"], "see", ["adventure", "humor", "independence"], "energetic", "surf instructor", "Has a rule to say yes to any plan that starts before sunrise.", "Says yes to almost every plan."),
    ("bot_grace", "Grace", 36, "woman", ["man"], "Northgate", 2, 2, 40, ["baking", "hiking", "volunteering"], ["walk", "coffee"], "long_term", ["kindness", "family", "faith"], "warm", "nurse", "Leaves banana bread on neighbors' doorsteps without a note.", "Bakes for the neighbors, hikes on Sundays."),
    ("bot_morgan", "Morgan", 32, "nonbinary", ["nonbinary", "woman", "man"], "Old Town", 2, 2, 44, ["poetry", "coffee", "cats"], ["coffee", "culture"], "long_term", ["honesty", "kindness", "curiosity"], "thoughtful", "copywriter", "Writes one line of poetry every morning before coffee, even on bad days.", "Two cats, one poetry notebook, zero rush."),
    ("bot_daniel", "Daniel", 28, "man", ["man", "nonbinary"], "University", 2, 3, 52, ["bookstores", "piano", "coffee"], ["coffee", "culture"], "long_term", ["growth", "honesty", "kindness"], "warm", "software engineer", "Takes piano lessons from his eight-year-old niece.", "Plays piano badly and enthusiastically."),
    ("bot_lena", "Lena", 29, "woman", ["woman", "nonbinary"], "Riverside", 3, 2, 40, ["pottery", "hiking", "coffee"], ["walk", "activity"], "long_term", ["kindness", "growth", "adventure"], "warm", "physical therapist", "Gave every friend a lopsided mug she made and calls it the imperfect collection.", "Makes slightly lopsided mugs."),
    ("bot_tom", "Tom", 38, "man", ["woman"], "South Suburbs", 3, 3, 45, ["fishing", "cooking"], ["food", "walk"], "long_term", ["family", "loyalty", "stability"], "dry", "electrician", "Knows every fishing spot within 30 miles and shares none of them.", "Lake person, grill person."),
    ("bot_zoe", "Zoe", 24, "woman", ["man"], "Eastside", 5, 5, 30, ["dancing", "nightlife", "travel"], ["food", "activity"], "see", ["adventure", "humor", "ambition"], "energetic", "event planner", "Planned three surprise parties this year, one of them for herself.", "Fast friends, faster plans."),
    ("bot_marcus", "Marcus", 33, "man", ["man"], "Downtown", 3, 2, 47, ["museums", "cooking", "hiking"], ["coffee", "walk"], "long_term", ["honesty", "family", "growth"], "warm", "history teacher", "Makes a different soup every Sunday and rates each one in a notebook.", "Sunday soup, Saturday trail."),
    ("bot_ivy", "Ivy", 27, "woman", ["woman"], "Old Town", 2, 2, 41, ["reading", "tea", "live music"], ["coffee", "culture"], "long_term", ["kindness", "curiosity", "honesty"], "thoughtful", "librarian", "Leaves handwritten bookmarks with tiny reviews in returned books.", "Bookmarks in every bag."),
    ("bot_owen", "Owen", 27, "man", ["woman"], "Hillcrest", 2, 3, 44, ["board games", "baking", "hiking"], ["walk", "coffee"], "long_term", ["humor", "kindness", "family"], "warm", "UX designer", "Brings homemade snacks to every game night and keeps a snack spreadsheet.", "Brings snacks to everything."),
    ("bot_ana", "Ana", 31, "woman", ["man", "woman"], "Old Town", 3, 2, 50, ["photography", "coffee", "travel"], ["coffee", "walk"], "long_term", ["adventure", "honesty", "independence"], "warm", "travel photographer", "Takes the scenic route on purpose and is late to everything by exactly five minutes.", "Takes the scenic route on purpose."),
]


ANSWER_KEYS = ["name_age", "gender", "location", "max_distance", "age_range", "interests", "values", "my_pace",
               "partner_pace", "work", "goal", "first_meet", "story", "style"]
# Like real users, some demo people skipped a few questions. Their twins can't talk about those,
# and the score treats them as unknown instead of guessing.
SKIPPED = {"bot_sam": ["values"], "bot_nina": ["goal"], "bot_riley": ["my_pace", "partner_pace"],
           "bot_maya": ["work", "story"], "demo_alex": ["work"]}
SKIP_DEFAULTS = {"values": {"values": []}, "interests": {"interests": []}, "story": {"story": ""},
                 "my_pace": {"my_pace": 3}, "partner_pace": {"partner_pace": 3},
                 "work": {"work_hours": 40, "fast_paced": False}, "goal": {"goal": "see"}}


def _apply_skips(u):
    keys = SKIPPED.get(u["id"], [])
    if keys:
        u["onboarding"]["answered"] = [k for k in ANSWER_KEYS if k not in keys]
        for k in keys:
            u["prefs"].update(SKIP_DEFAULTS.get(k, {}))  # the same defaults a real skip leaves behind
    return u


# Students for Echo (the CSC318 front end, UTSG students): same columns as BOT_ROWS. They live in University,
# are tagged "campus", and are left out of the twin evaluation so its numbers stay comparable across runs.
CAMPUS_ROWS = [
    ("campus_noah", "Noah", 21, "man", ["woman"], "University", 2, 2, 12, ["climbing", "coffee", "indie films"], ["coffee", "walk"], "long_term", ["honesty", "kindness", "humor"], "warm", "3rd-year psychology student", "Keeps a ranked list of campus study spots by how many outlets they have.", "Library by day, climbing gym by night."),
    ("campus_ella", "Ella", 20, "woman", ["man", "nonbinary"], "University", 3, 3, 8, ["baking", "board games", "reading"], ["coffee", "culture"], "see", ["kindness", "curiosity", "humor"], "thoughtful", "2nd-year English student", "Bakes for her floor during exam season and tapes a study tip to every batch.", "Will bring snacks to the study group."),
    ("campus_omar", "Omar", 22, "man", ["man", "nonbinary"], "University", 3, 3, 15, ["running", "photography", "coffee"], ["walk", "coffee"], "long_term", ["growth", "honesty", "ambition"], "dry", "4th-year computer science student", "Photographs the same bench by the library every season and has four years of it.", "Early runs, late commits."),
    ("campus_sofia", "Sofia", 21, "woman", ["woman", "nonbinary"], "University", 2, 2, 10, ["museums", "indie music", "thrifting"], ["culture", "coffee"], "long_term", ["honesty", "kindness", "independence"], "warm", "3rd-year art history student", "Thrifts one jacket a month and writes down where she thinks it has been.", "Galleries, record bins, second-hand everything."),
    ("campus_jules", "Jules", 20, "nonbinary", ["woman", "man", "nonbinary"], "University", 3, 3, 6, ["yoga", "live music", "cooking"], ["food", "walk"], "friends_first", ["kindness", "growth", "curiosity"], "thoughtful", "2nd-year environmental science student", "Cooks one new dish from a different country every Sunday with their roommates.", "Slow mornings, loud concerts."),
    ("campus_ben", "Ben", 23, "man", ["woman", "nonbinary"], "University", 4, 3, 20, ["video games", "board games", "hiking"], ["activity", "coffee"], "see", ["humor", "loyalty", "adventure"], "energetic", "engineering master's student", "Runs a board game night that has met every Friday for two years.", "Board games on Friday, trails on Sunday."),
    ("campus_hana", "Hana", 22, "woman", ["man"], "University", 2, 3, 12, ["coffee", "reading", "photography"], ["coffee", "walk"], "long_term", ["honesty", "family", "kindness"], "warm", "4th-year life sciences student", "Shoots one roll of film a month and only develops it when it's full.", "Coffee in one hand, a novel in the other."),
    ("campus_leila", "Leila", 19, "woman", ["woman", "nonbinary"], "University", 4, 4, 5, ["dancing", "cooking", "travel"], ["food", "activity"], "see", ["adventure", "humor", "curiosity"], "energetic", "1st-year commerce student", "Joined five clubs in her first week and is still going to four of them.", "Says yes to the club fair, and to most plans."),
]
SKIPPED.update({"campus_ella": ["work"], "campus_jules": ["work"]})


def _campus(row):
    u = _person(row[0], True, *row[1:], max_distance=4, age_span=(2, 4))
    u["campus"] = True
    return _apply_skips(u)


def demo_bots():
    """20 fictional demo people, plus 8 students for Echo. Each one has a digital twin that chats for them."""
    people = {r[0]: _apply_skips(_person(r[0], True, *r[1:])) for r in BOT_ROWS}
    people.update({r[0]: _campus(r) for r in CAMPUS_ROWS})
    return people


def demo_protagonist():
    """A fully set-up demo user, so a demo can jump straight to the twins chatting."""
    u = _person("demo_alex", False, "Alex", 29, "man", ["woman", "nonbinary"], "Riverside", 2, 2, 45,
                ["coffee", "bookstores", "hiking", "film photography"], ["coffee", "walk"], "long_term",
                ["honesty", "kindness", "curiosity"], "warm", "product designer",
                "Keeps a list of every cafe in the city and is 41 places in.",
                "Quiet at first, very loyal once comfortable.", max_distance=8, age_span=(4, 4))
    u["agent"]["share"]["neighborhood"] = False
    _apply_skips(u)  # Alex skipped the work-hours question, so "Teach your twin" has something to ask
    return u
