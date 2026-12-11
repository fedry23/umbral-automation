import unittest

from scripts.reserve_shot_retry import failure_summary, needs_retry, prompts


class ReserveShotRetryTests(unittest.TestCase):
    def test_composition_changes_but_action_and_identity_stay(self):
        shot = {"action": "a man pulls the red handle", "camera": "medium side view",
                "visible_cast": ["man"], "references": ["man", "door"]}
        anchors = {"man": "one man in a grey coat", "door": "painted oak door"}
        variants = prompts(shot, anchors, "original prompt", lambda s: len(s) < 110)
        self.assertEqual(variants[0], "original prompt")
        self.assertGreaterEqual(len(variants), 3)
        self.assertEqual(len(set(variants)), len(variants))
        for value in variants[1:]:
            self.assertIn(shot["action"], value)
            self.assertIn(anchors["man"], value)
            self.assertIn(anchors["door"], value)

    def test_technical_rejection_or_nonpositive_margin_retries(self):
        technical = dict(reasons=["near_duplicate"], score=12, semantic_score=None, semantic_margin=None)
        wrong = dict(reasons=[], score=12, semantic_score=25, semantic_margin=-.27)
        correct = dict(reasons=[], score=12, semantic_score=25, semantic_margin=.03)
        self.assertTrue(needs_retry([technical, wrong]))
        self.assertFalse(needs_retry([technical, wrong, correct]))
        self.assertEqual(failure_summary([technical, wrong]),
                         [{"technical":["near_duplicate"], "margin":None},
                          {"technical":[], "margin":-.27}])
