"""Today when there are no picks: say the true reason, let undecided people come back, never re-pair decided ones.

    python3 -m unittest discover tests
"""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app")]

import engine as E  # noqa: E402
from engine import Engine, now, seed  # noqa: E402
from llm import LLM  # noqa: E402
from store import Store  # noqa: E402

E.time.sleep = lambda s: None


def fresh():
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))
    return eng, eng.db


def run_today(eng, uid="demo_alex"):
    day = eng.day()
    eng.db["runs"].setdefault(uid, {})[day] = {"status": "running", "started": now(), "talks": [], "suggested": []}
    eng.jobs[uid] = {"running": True, "text": "", "done": 0, "total": 0, "live": None, "day": day}
    eng._run(uid, day)
    eng.jobs[uid]["running"] = False
    return eng.db["runs"][uid][day]


def chatted(eng, run):
    return {eng.other_of(eng.db["talks"][t], "demo_alex") for t in run["talks"] if eng.db["talks"][t]["status"] == "done"}


class EmptyToday(unittest.TestCase):
    def run_until_everyone_met(self, eng):
        for _ in range(10):
            run = run_today(eng)
            if not chatted(eng, run):
                return run
            eng.next_day()
        self.fail("Alex never ran out of people")

    def test_met_everyone_says_so_and_when_people_come_back(self):
        eng, db = fresh()
        run = self.run_until_everyone_met(eng)
        empty = eng.today_view("demo_alex")["empty"]
        self.assertEqual(empty["reason"], "met_everyone")
        self.assertTrue(empty["back_on"])
        self.assertGreater(run["met_recently"], 0)

    def test_undecided_people_come_back_after_a_week_decided_ones_never(self):
        eng, db = fresh()
        first = run_today(eng)
        met = sorted(chatted(eng, first))
        self.assertGreaterEqual(len(met), 2)
        decided, undecided = met[0], met[1:]
        tid = next(t for t in first["talks"] if eng.other_of(db["talks"][t], "demo_alex") == decided)
        db["decisions"][tid] = {decided: {"choice": "no", "at": now() - 1}}  # only the other person answered
        seen_again = set()
        for _ in range(E.REVISIT_DAYS + 3):
            eng.next_day()
            seen_again |= chatted(eng, run_today(eng))
        self.assertNotIn(decided, seen_again)
        self.assertTrue(set(undecided) & seen_again)

    def test_nobody_in_range(self):
        eng, db = fresh()
        db["users"]["demo_alex"]["prefs"].update({"age_min": 70, "age_max": 75})
        run_today(eng)
        self.assertEqual(eng.today_view("demo_alex")["empty"]["reason"], "nobody_in_range")

    def test_yesterdays_status_line_is_not_shown_today(self):
        eng, db = fresh()
        eng.jobs["demo_alex"] = {"running": False, "text": "Your twin had 2 first chats today.", "done": 2, "total": 2,
                                 "live": None, "day": "2000-01-01"}
        self.assertEqual(eng.job("demo_alex")["text"], "")


if __name__ == "__main__":
    unittest.main()
