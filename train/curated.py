"""20 hand-written training personas (separate from the 21 demo personas, which stay held out for the eval).

v1 (first 10) and v2 (last 10). Eight are deliberately incomplete, so the model learns what to do about
what it wasn't told: say it'd rather talk about that in person (pace, values, goal), or keep the week
general without numbers (work hours).
  v1: Nadia skipped values and story, Lucia never shared work hours, Ezra hides his weekly rhythm.
  v2: Iris skipped both pace questions, Jonah skipped what he's hoping for, Noor skipped values and story,
      Tess never shared work hours, Diego hides his weekly rhythm.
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
    # v2
    ("tr_amara", "Amara", 29, "woman", ["man"], "Northgate", 3, 3, 40, ["hiking", "film photography", "brunch"], ["walk", "coffee"], "long_term",
     ["honesty", "adventure", "humor"], "warm", "pharmacist", "Develops her own film in a closet she turned into a darkroom.", "Up early for trails, late for brunch."),
    ("tr_felix", "Felix", 32, "man", ["woman"], "Eastside", 1, 2, 45, ["chess", "baking", "history podcasts"], ["coffee", "culture"], "long_term",
     ["kindness", "stability", "curiosity"], "thoughtful", "accountant", "Bakes the same rye loaf every week and writes down what changed.", "Quiet at first. I ask a lot of questions later."),
    ("tr_iris", "Iris", 27, "woman", ["man", "woman"], "University", 3, 3, 38, ["live music", "thrift shopping", "cycling"], ["activity", "food"], "see",
     ["adventure", "humor", "independence"], "energetic", "grad student", "Has seen the same local band play eleven times.", "Down for almost anything once."),
    ("tr_jonah", "Jonah", 34, "man", ["woman", "nonbinary"], "Harbor", 2, 3, 50, ["sailing", "cooking", "jazz"], ["walk", "food"], "long_term",
     ["loyalty", "growth", "humor"], "dry", "marine engineer", "Fixes old radios and gives them away once they work.", "boats, radios, decent pasta"),
    ("tr_noor", "Noor", 30, "woman", ["man"], "Downtown", 4, 4, 52, ["running", "museums", "spicy food"], ["coffee", "culture"], "long_term",
     [], "warm", "product designer", "", "I plan my weekends around new places to eat."),
    ("tr_diego", "Diego", 28, "man", ["man"], "Old Town", 3, 3, 46, ["soccer", "street food", "film"], ["food", "activity"], "see",
     ["humor", "loyalty", "adventure"], "energetic", "paramedic", "Keeps a ranked list of every taco truck in town.", "Long shifts, big appetite."),
    ("tr_tess", "Tess", 35, "woman", ["woman"], "Westpark", 2, 2, 42, ["gardening", "crosswords", "folk music"], ["walk", "coffee"], "long_term",
     ["kindness", "honesty", "family"], "dry", "veterinarian", "Names every tomato plant and talks to them when nobody's around.", "plants, puzzles, other people's dogs"),
    ("tr_malik", "Malik", 31, "man", ["man", "nonbinary"], "Riverside", 4, 3, 40, ["basketball", "board games", "cooking"], ["food", "activity"], "friends_first",
     ["humor", "curiosity", "kindness"], "warm", "high school teacher", "Hosts a board game night that hasn't missed a Friday in two years.", "Teacher by day, game night host on Fridays."),
    ("tr_clara", "Clara", 26, "woman", ["man", "nonbinary"], "Hillcrest", 2, 2, 36, ["painting", "yoga", "tea"], ["culture", "coffee"], "friends_first",
     ["kindness", "growth", "honesty"], "thoughtful", "art teacher", "Paints the view from her window every season, same frame each time.", "Calm, a little shy, a good listener."),
    ("tr_rowan", "Rowan", 33, "nonbinary", ["woman", "man", "nonbinary"], "Eastside", 3, 2, 44, ["climbing", "sci-fi", "baking"], ["activity", "walk"], "long_term",
     ["honesty", "curiosity", "independence"], "dry", "software tester", "Breaks things for a living and fixes bikes for fun.", "will find the bug in your plan"),
]
V2 = {r[0] for r in ROWS[10:]}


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
    out["tr_iris"]["onboarding"]["answered"] = ESSENTIALS + [k for k in DEEP if k not in ("my_pace", "partner_pace")]
    out["tr_jonah"]["onboarding"]["answered"] = ESSENTIALS + [k for k in DEEP if k != "goal"]
    out["tr_noor"]["onboarding"]["answered"] = ESSENTIALS + [k for k in DEEP if k not in ("values", "story")]
    out["tr_tess"]["onboarding"]["answered"] = ESSENTIALS + [k for k in DEEP if k != "work"]
    out["tr_diego"]["agent"]["share"]["lifestyle"] = False
    return out
