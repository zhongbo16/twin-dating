"""Echo on twin-dating: profile mapping, privacy floor, unknowns stay unknown, picks come back as Echo profiles.

    python3 -m unittest discover tests
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app")]

import engine as E  # noqa: E402
import echo_api  # noqa: E402
from engine import Engine, now, seed  # noqa: E402
from llm import LLM  # noqa: E402
from store import Store  # noqa: E402

E.time.sleep = lambda s: None

NOAH_FAN = {  # a 20-year-old student, as Echo's setup sends her
    "name": "Mia", "age": 20, "program": "Psychology", "year": "2nd year", "gender": "woman", "seeking": ["man"],
    "ageRange": [19, 24], "interests": ["Bouldering", "Coffee spots", "Indie films"],
    "values": ["Honest communication", "Kindness", "Respecting boundaries"], "goal": "long-term", "share": {},
}


def fresh():
    return Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))


def run_today(eng, uid):
    day = eng.day()
    eng.db["runs"].setdefault(uid, {})[day] = {"status": "running", "started": now(), "talks": [], "suggested": []}
    eng.jobs[uid] = {"running": True, "text": "", "done": 0, "total": 0, "live": None, "day": day}
    eng._run(uid, day)


class Mapping(unittest.TestCase):
    def test_refuses_fields_echo_must_never_send(self):
        for extra in ("instagram", "bio", "quickChat", "reflection", "pronouns"):
            with self.assertRaises(ValueError, msg=extra):
                echo_api.to_twin_user({**NOAH_FAN, extra: "x"})

    def test_needs_who_to_meet(self):
        with self.assertRaises(ValueError):
            echo_api.to_twin_user({**NOAH_FAN, "seeking": []})

    def test_answers_without_an_equivalent_stay_unknown(self):
        prefs, share, answered = echo_api.to_twin_user({**NOAH_FAN, "goal": "casual"})
        self.assertNotIn("goal", answered)
        # Echo's pace (chat first / meet soon) isn't twin-dating's pace (how fast you open up): never answered.
        self.assertNotIn("my_pace", answered)
        self.assertFalse(share["pace"])
        # "Respecting boundaries" has no twin-dating value: dropped, not swapped for another.
        self.assertEqual(prefs["values"], ["honesty", "kindness"])

    def test_share_switches(self):
        _, share, _ = echo_api.to_twin_user({**NOAH_FAN, "share": {"interests": False, "values": False, "program": False}})
        self.assertFalse(share["interests"])
        self.assertFalse(share["looking_for"])
        prefs, share, _ = echo_api.to_twin_user({**NOAH_FAN, "share": {"program": False}})
        self.assertEqual(prefs["job"], "")

    def test_twin_says_student_not_works_as(self):
        eng = fresh()
        uid = echo_api.save_profile(eng, "", NOAH_FAN)
        facts = " ".join(eng.twin_facts(eng.user(uid)))
        self.assertIn("you're a 2nd year Psychology student", facts)
        self.assertNotIn("work as", facts)
        self.assertIn("in person", facts)  # pace was never shared


class Today(unittest.TestCase):
    def test_picks_are_echo_profiles_with_only_shared_facts(self):
        eng = fresh()
        uid = echo_api.save_profile(eng, "", NOAH_FAN)
        run_today(eng, uid)
        out = echo_api.today(eng, uid)
        self.assertTrue(out["picks"], out["empty"])
        for pick in out["picks"]:
            p, ins = pick["profile"], pick["insight"]
            other = eng.user(p["id"])
            self.assertIn(other["prefs"]["gender"], NOAH_FAN["seeking"])
            self.assertFalse(p["share"]["pace"])  # never shown: different meaning in Echo
            self.assertNotIn("instagram", p)
            if not eng._known(other, "goal"):
                self.assertFalse(p["share"]["goal"])
            self.assertTrue(ins["talk"] and isinstance(ins["why"], list))

    def test_profile_updates_keep_the_same_user(self):
        eng = fresh()
        uid = echo_api.save_profile(eng, "", NOAH_FAN)
        self.assertEqual(echo_api.save_profile(eng, uid, {**NOAH_FAN, "name": "Mia R"}), uid)
        # Someone else's uid (not an Echo profile) is never overwritten.
        self.assertNotEqual(echo_api.save_profile(eng, "demo_alex", NOAH_FAN), "demo_alex")

    def test_interested_is_chat_first_and_no_one_hears_a_no(self):
        eng = fresh()
        uid = echo_api.save_profile(eng, "", NOAH_FAN)
        run_today(eng, uid)
        tid = echo_api.today(eng, uid)["picks"][0]["insight"]["talk"]
        state = echo_api.decide(eng, uid, tid, "interested")
        self.assertIn(state["state"], ("sent", "mutual"))
        self.assertEqual(eng.db["decisions"][tid][uid]["choice"], "chat")
        with self.assertRaises(ValueError):
            echo_api.decide(eng, uid, tid, "pass")


if __name__ == "__main__":
    unittest.main()
