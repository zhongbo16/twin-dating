"""The privacy floor and the no-rejection rule, as executable checks (offline, scripted fallbacks).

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

E.time.sleep = lambda s: None  # no live-view pauses


def fresh():
    eng = Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))
    return eng, eng.db


def run_day(eng, uid, day=None):
    day = day or eng.day()
    eng.db["runs"].setdefault(uid, {})[day] = {"status": "running", "started": now(), "talks": [], "suggested": []}
    eng.jobs[uid] = {"running": True, "text": "", "done": 0, "total": 0, "live": None}
    eng._run(uid, day)
    return eng.db["runs"][uid][day]


def a_talk(eng, uid):
    t = next(t for t in eng.db["talks"].values() if uid in (t["a"], t["b"]) and t["status"] == "done")
    return t["id"], eng.other_of(t, uid)


class TwinNeverSaysPrivateThings(unittest.TestCase):
    def test_checkin_notes_never_reach_twin_facts(self):
        eng, db = fresh()
        run_day(eng, "demo_alex")
        tid, other = a_talk(eng, "demo_alex")
        name = eng.user(other)["prefs"]["name"]
        eng.checkin("demo_alex", tid, 1, "maybe", "different", "felt off")
        facts = " ".join(eng.twin_facts(eng.user("demo_alex")))
        self.assertTrue(db["users"]["demo_alex"]["learned"])
        for note in db["users"]["demo_alex"]["learned"]:
            self.assertNotIn(note, facts)
        self.assertNotIn(name, facts)

    def test_hidden_job_is_never_shown_or_said(self):
        eng, db = fresh()
        sam = db["users"]["bot_sam"]
        job = sam["prefs"]["job"]
        sam["agent"]["share"]["job"] = False
        self.assertNotIn(job, " ".join(eng.twin_facts(sam)))
        self.assertNotIn(job, eng.glimpse(sam))
        self.assertIsNone(eng.person_card(sam, 1.0)["job"])
        alex = db["users"]["demo_alex"]
        ctx = eng.chat_context(sam, alex)
        probs = eng.check_twin(f"I work as a {job.lower()}, it's fun", [], "a", sam, alex, 1, ctx)
        self.assertIn("private", {p.split(":")[0] for p in probs})

    def test_hidden_story_becomes_an_in_person_question(self):
        eng, db = fresh()
        sam, alex = db["users"]["bot_sam"], db["users"]["demo_alex"]
        story = sam["prefs"]["story"]
        self.assertTrue(story)
        sam["agent"]["share"]["story"] = False
        self.assertNotIn(story, " ".join(eng.twin_facts(sam)))
        pts = eng.talking_points(alex, sam)
        self.assertIsNone(pts["story"])
        self.assertIn("in person", pts["open"][0]["text"])

    def test_unanswered_areas_never_appear_as_facts_on_cards(self):
        eng, db = fresh()
        for uid in db["users"]:
            u = db["users"][uid]
            card = eng.person_card(u, 1.0)
            if not eng._known(u, "my_pace"):
                self.assertIsNone(card["pace"], uid)
            if not eng._known(u, "goal"):
                self.assertIsNone(card["goal"], uid)


class NoRejection(unittest.TestCase):
    def test_a_no_looks_exactly_like_no_answer(self):
        eng, db = fresh()
        run_day(eng, "demo_alex")
        tid, other = a_talk(eng, "demo_alex")
        db["decisions"][tid] = {"demo_alex": {"choice": "meet", "at": now() - 1}}
        silent = eng.decision_state("demo_alex", tid)
        db["decisions"][tid][other] = {"choice": "no", "at": now() - 1}
        refused = eng.decision_state("demo_alex", tid)
        self.assertEqual(silent, refused)

    def test_block_looks_closed_to_both_and_never_matches_again(self):
        eng, db = fresh()
        run_day(eng, "demo_alex")
        tid, other = a_talk(eng, "demo_alex")
        db["decisions"][tid] = {"demo_alex": {"choice": "meet", "at": now() - 1}, other: {"choice": "meet", "at": now() - 1}}
        eng.block("demo_alex", tid, "uncomfortable")
        for uid in ("demo_alex", other):
            self.assertEqual(eng.decision_state(uid, tid)["state"], "closed")
        with self.assertRaises(ValueError):
            eng.chat_send(other, tid, "hi")
        run_day(eng, other, "2099-01-01")
        later = [t for t in db["talks"].values() if t["day"] == "2099-01-01" and other in (t["a"], t["b"])]
        self.assertNotIn("demo_alex", {eng.other_of(t, other) for t in later})


class HonestPicks(unittest.TestCase):
    def test_talk_first_chats_rank_last_and_cards_say_so(self):
        eng, db = fresh()
        run = run_day(eng, "demo_alex")
        done = [db["talks"][t] for t in run["talks"] if db["talks"][t]["status"] == "done"]
        self.assertTrue(all("not_yet" in t for t in done))
        picks = [db["talks"][t] for t in run["suggested"]]
        flags = [bool(t["not_yet"]) for t in picks]
        self.assertEqual(flags, sorted(flags))  # any "talk first" pick comes after every ordinary one
        if any(t["not_yet"] for t in picks):
            self.assertFalse([t for t in done if not t["not_yet"] and t["id"] not in run["suggested"]
                              and t["score"]["total"] >= E.MIN_SCORE])
        for card in eng.today_view("demo_alex")["cards"]:
            self.assertIn("not_yet", card)
            self.assertIn("topic", card)


class YourData(unittest.TestCase):
    def setUp(self):
        self.eng, self.db = fresh()
        self.uid = self.eng.new_user()
        u = self.db["users"]["demo_alex"]
        mine = self.db["users"][self.uid]
        mine["prefs"], mine["onboarding"] = dict(u["prefs"], name="Robin"), dict(u["onboarding"])
        mine["agent"] = {"look": "A", "share": dict(u["agent"]["share"])}
        run_day(self.eng, self.uid)
        self.tid, self.other = a_talk(self.eng, self.uid)
        self.db["decisions"][self.tid] = {self.uid: {"choice": "meet", "at": now() - 1},
                                          self.other: {"choice": "no", "at": now() - 1}}
        self.db["checkins"].append({"uid": self.other, "talk": self.tid, "again": "no", "note": "private", "at": now()})
        self.db["reports"].append({"by": self.other, "about": self.uid, "talk": self.tid, "reason": "other", "at": now()})

    def test_export_has_my_data_and_nobody_elses_secrets(self):
        out = self.eng.export_user(self.uid)
        self.assertEqual(out["profile"]["prefs"]["name"], "Robin")
        self.assertTrue(out["twin_chats"])
        flat = repr(out)
        self.assertNotIn("'no'", flat)          # the other person's decision never leaks
        self.assertNotIn("private", flat)       # nor their check-in
        self.assertEqual(out["my_reports"], [])  # nor reports about me

    def test_delete_removes_everything_but_safety_reports(self):
        self.eng.delete_user(self.uid)
        self.assertNotIn(self.uid, self.db["users"])
        self.assertNotIn(self.tid, self.db["talks"])
        self.assertNotIn(self.tid, self.db["decisions"])
        self.assertFalse([c for c in self.db["checkins"] if c["talk"] == self.tid])
        self.assertNotIn(self.uid, self.db["runs"])
        for runs in self.db["runs"].values():
            for run in runs.values():
                self.assertNotIn(self.tid, run["talks"])
        self.assertTrue([r for r in self.db["reports"] if r["about"] == self.uid])
        self.eng.today_view(self.other)  # the other side's Today still renders

    def test_demo_profile_cannot_be_deleted(self):
        with self.assertRaises(ValueError):
            self.eng.delete_user("demo_alex")


if __name__ == "__main__":
    unittest.main()
