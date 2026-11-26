"""10 hand-written training personas (separate from the 21 demo personas, which stay held out for the eval).

Three are deliberately incomplete, so the model learns to stay vague about what it wasn't told:
  Nadia skipped the values and story questions, Lucia never shared work hours,
  and Ezra hides his weekly rhythm from his twin.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "app"))
from world import _person  # noqa: E402

ESSENTIALS = ["name_age", "gender", "location", "max_distance", "age_range"]
DEEP = ["interests", "values", "my_pace", "partner_pace", "work", "goal", "first_meet", "story", "style"]

# id, name, age, gender, seeking, hood, pace, partner pace, hours, interests, first meet, goal, values, style, job, story, about
ROWS = [
    ("tr_mateo", "Mateo", 31, "man", ["woman"], "Old Town", 2, 2, 48, ["farmers markets", "cooking", "vinyl records"], ["coffee", "food"], "long_term",
     ["loyalty", "humor", "family"], "dry", "sous chef", "Keeps a notebook of every dish that went wrong and why.", "Quiet in the kitchen, louder about food."),
    ("tr_hana", "Hana", 28, "woman", ["man"], "Riverside", 2, 3, 42, ["pottery", "trail running", "tea"], ["walk", "coffee"], "long_term",
     ["kindness", "honesty", "growth"], "thoughtful", "speech therapist", "Throws one bowl every Sunday and keeps only the lopsided ones.", "I listen for a living and still love a good story."),
    ("tr_theo", "Theo", 34, "man", ["woman"], "Downtown", 3, 2, 55, ["cycling", "old maps", "jazz"], ["coffee", "walk"], "long_term",
     ["curiosity", "stability", "honesty"], "warm", "city planner", "Knows the history of every bridge downtown and will tell you about it.", "Busy weeks, slow Sunday rides."),
    ("tr_nadia", "Nadia", 30, "woman", ["man", "woman"], "University", 4, 3, 38, ["salsa", "karaoke", "street food"], ["food", "activity"], "see",
     [], "energetic", "lab technician", "", "Say yes to the plan, figure out the rest later."),
    ("tr_sol", "Sol", 27, "nonbinary", ["woman", "man", "nonbinary"], "Eastside", 2, 2, 35, ["sci-fi novels", "birdwatching", "crosswords"], ["culture", "coffee"], "friends_first",
     ["kindness", "curiosity", "honesty"], "dry", "bookseller", "Hides handwritten recommendations inside used books at work.", "small talk is hard, book talk is easy"),
    ("tr_ezra", "Ezra", 29, "man", ["man", "nonbinary"], "Hillcrest", 3, 3, 45, ["bouldering", "cooking classes", "podcasts"], ["activity", "coffee"], "long_term",
     ["growth", "loyalty", "humor"], "warm", "physical therapist", "Is slowly perfecting one ramen recipe and tracks every attempt in a spreadsheet.", "Will absolutely ask about your weekend plans."),
    ("tr_lucia", "Lucia", 33, "woman", ["woman"], "Old Town", 1, 2, 40, ["poetry", "swimming", "museums"], ["culture", "walk"], "long_term",
     ["honesty", "stability", "family"], "thoughtful", "translator", "Translates song lyrics for fun and argues with herself about word choice.", "Slow to open up, worth the wait."),
    ("tr_kenji", "Kenji", 36, "man", ["woman"], "Westpark", 2, 2, 40, ["camping", "woodworking", "fishing"], ["walk", "coffee"], "long_term",
     ["family", "loyalty", "kindness"], "dry", "carpenter", "Builds birdhouses for neighbors and refuses to take money for them.", "Good with my hands, slower with words."),
    ("tr_ruby", "Ruby", 25, "woman", ["man"], "Downtown", 5, 4, 30, ["festivals", "road trips", "comedy shows"], ["food", "activity"], "see",
     ["adventure", "humor", "ambition"], "energetic", "event photographer", "Takes one photo of every sunset she sees, no exceptions.", "Always down for a spontaneous plan!"),
    ("tr_wren", "Wren", 31, "woman", ["man", "nonbinary"], "Harbor", 3, 2, 44, ["kayaking", "baking", "board games"], ["walk", "food"], "long_term",
     ["kindness", "family", "humor"], "warm", "nurse", "Bakes too much bread on night-shift weeks and leaves loaves for the neighbors.", "Night shifts, bread, and very competitive board games."),
]


def curated():
    out = {}
    for r in ROWS:
        u = _person(r[0], True, *r[1:], max_distance=10)
        u["demo"] = False
        out[u["id"]] = u
    # incomplete profiles
    out["tr_nadia"]["onboarding"]["answered"] = ESSENTIALS + [k for k in DEEP if k not in ("values", "story")]
    out["tr_lucia"]["onboarding"]["answered"] = ESSENTIALS + [k for k in DEEP if k != "work"]
    out["tr_ezra"]["agent"]["share"]["lifestyle"] = False
    return out
