"""Dataset-level checks on the humanized training chats (the same ones build_dataset.py enforces).

    python3 -m unittest discover tests
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(ROOT, "app"), os.path.join(ROOT, "train")]

import build_dataset as B  # noqa: E402


class TrainingData(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.chats = B.load_chats()

    def test_no_stock_phrases(self):
        rep = B.repetition_problems(self.chats)
        self.assertEqual(rep, [], "\n".join(f"{n}x {k}" for k, n in rep[:20]))

    def test_validation_has_no_copies_of_training_lines(self):
        leaks = B.leak_problems(self.chats)
        self.assertEqual(leaks, [], "\n".join(f"{c} msg {i}: {t}" for c, i, t, _ in leaks[:20]))

    def test_validation_is_held_out_people(self):
        valid = [c for c in self.chats if B.is_valid(c)]
        self.assertTrue(6 <= len(valid) <= 12, len(valid))
        train_people = {p for c in self.chats if not B.is_valid(c) for p in (c["a"], c["b"])}
        self.assertFalse(train_people & B.VALID_PERSONAS)

    def test_checks_catch_known_bad_data(self):
        """The checks fail on the mistakes they exist for."""
        line = {"text": "That sounds nice. Let me check my week."}
        stock = [{"id": f"x{i}", "a": "tr_mateo", "b": "tr_hana", "messages": [line] * 10} for i in range(2)]
        self.assertTrue(B.repetition_problems(stock))
        leak = [{"id": "t", "a": "tr_mateo", "b": "tr_hana", "messages": [{"text": "kindness, honesty, family. you"}] * 10},
                {"id": "v", "a": "tr_malik", "b": "tr_hana", "messages": [{"text": "Kindness, honesty, family. You?"}] * 10}]
        self.assertTrue(B.leak_problems(leak))


if __name__ == "__main__":
    unittest.main()
