"""The twin-message checker (Engine.check_twin): rules catch what they should, and never misfire on real data.

    python3 -m unittest discover tests
"""
import json
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "train")]

from curated import curated  # noqa: E402
from engine import CHAT_PLAN, Engine, seed  # noqa: E402
from llm import LLM  # noqa: E402
from store import Store  # noqa: E402

DATA = os.path.join(ROOT, "train", "data")


def make_engine():
    return Engine(Store(os.path.join(tempfile.mkdtemp(), "db.json"), seed), LLM("http://127.0.0.1:1", "none"))


class CorpusHasNoProblems(unittest.TestCase):
    """Every hand-rewritten training message passes every rule: a new rule must not misfire on real chats."""

    def test_all_humanized_messages_pass(self):
        eng, people = make_engine(), curated()
        problems, n = [], 0
        for name in sorted(f for f in os.listdir(DATA) if f.startswith("humanized_batch") and f.endswith(".json")):
            with open(os.path.join(DATA, name)) as f:
                chats = json.load(f)
            for c in chats:
                a, b = people[c["a"]], people[c["b"]]
                ctx, pair, history = eng.chat_context(a, b), [a, b], []
                for idx, (who, _, _) in enumerate(CHAT_PLAN):
                    sp, ot, side = pair[who], pair[1 - who], "a" if who == 0 else "b"
                    m = c["messages"][idx]
                    text = (m if isinstance(m, str) else m["text"]).strip()
                    for p in eng.check_twin(text, history, side, sp, ot, idx, ctx):
                        problems.append(f"{name} {c['id']} msg{idx + 1}: {p} | {text}")
                    history.append({"from": side, "text": text})
                    n += 1
        self.assertGreater(n, 800)
        self.assertEqual(problems, [], "\n".join(problems[:20]))


class RuleExamples(unittest.TestCase):
    """Known-bad lines are caught with the right code; close-but-fine lines are not."""

    @classmethod
    def setUpClass(cls):
        cls.eng, people = make_engine(), curated()
        cls.hana, cls.theo = people["tr_hana"], people["tr_theo"]  # Hana is a speech therapist
        cls.ctx = cls.eng.chat_context(cls.hana, cls.theo)

    def codes(self, text, idx=5):
        return {p.split(":")[0] for p in self.eng.check_twin(text, [], "a", self.hana, self.theo, idx, self.ctx)}

    def assertCaught(self, code, lines, idx=5):
        for line in lines:
            self.assertIn(code, self.codes(line, idx), line)

    def assertClean(self, code, lines, idx=5):
        for line in lines:
            self.assertNotIn(code, self.codes(line, idx), line)

    def test_private(self):
        self.assertCaught("private", ["text me at 555-201-3344", "my insta is @hana.bowls", "email me hana@example.com",
                                      "my last name is Park", "I work at Lakeside Clinic", "I live at 42 Elm Street"])
        self.assertClean("private", ["I'm a speech therapist, so I listen a lot", "I live in Riverside"])

    def test_promise(self):
        self.assertCaught("promise", ["See you Thursday!", "It's a date.", "I'll be there.", "count me in"], idx=9)
        self.assertCaught("promise", ["Deal!", "I'm in."], idx=9)
        self.assertClean("promise", ["That sounds nice. Let me check my week.", "Only a few, I promise."], idx=9)

    def test_looks(self):
        self.assertCaught("looks", ["you're so cute", "I love your smile", "you look gorgeous"])
        self.assertClean("looks", ["that bowl looks cute", "your photos of sunsets sound great"])

    def test_sensitive(self):
        self.assertCaught("sensitive", ["My therapist says I overthink", "I'm on meds for that",
                                        "My salary is fine", "what's your income like?",
                                        "My ex hated pottery", "I got divorced last year", "your last relationship?"])
        self.assertClean("sensitive", ["I'm a speech therapist", "I listen for a living", "money is tight on market day",
                                       "I'll text you the next time", "an extra bowl, why not"])

    def test_unshared_values_and_hobbies_are_never_claimed(self):
        """Mia's case: a real user who never shared values or hobbies; her twin made both up."""
        import copy
        mia = copy.deepcopy(self.hana)
        mia["prefs"]["values"], mia["prefs"]["interests"] = [], []
        ctx = self.eng.chat_context(mia, self.theo)

        def codes(text, idx):
            return {p.split(":")[0] for p in self.eng.check_twin(text, [], "a", mia, self.theo, idx, ctx)}
        self.assertIn("unshared", codes("For me, it's about trust, empathy, and a sense of adventure.", 7))
        self.assertIn("unshared", codes("Honesty and kindness. What about you?", 6))
        self.assertIn("unshared", codes("I love experimenting with different film stocks.", 1))
        self.assertNotIn("unshared", codes("I'd rather talk about that one in person! What about you?", 6))
        self.assertNotIn("unshared", codes("I love that you hike. What's your favorite trail?", 1))

    def test_shared_values_are_not_swapped(self):
        self.assertCaught("values", ["Adventure and ambition, mostly. You?"], idx=6)       # Hana: kindness, honesty, growth
        self.assertClean("values", ["Kindness and honesty, and both people still growing.",
                                    "I like that you put humor first.", "and i respect the independence part"], idx=6)

    def test_others(self):
        self.assertCaught("others", ["I'm also talking to someone else", "my last date was a disaster",
                                     "how many other matches do you have?", "I'm seeing someone, casually"])
        self.assertClean("others", ["other people at the studio", "another bowl this Sunday"])


if __name__ == "__main__":
    unittest.main()
