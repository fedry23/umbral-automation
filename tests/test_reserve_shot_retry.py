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

    def test_trace_only_glass_gets_early_focus_without_replacing_action(self):
        # The 25 Dec AM reserve rejected shot 2; shot 3 intentionally shows
        # the hand. These are distinct visual targets.
        shot = {"action": "Four clean fingertip marks break the mist on the outside of a high window",
                "camera": "high oblique close-up", "references": ["place", "object"]}
        anchors = {"place": "third floor laundrette window", "object": "yellow cleaning cloth"}
        base = ", ".join([shot["action"], *anchors.values(), shot["camera"]])
        variants = prompts(shot, anchors, base, lambda s: len(s.split()) < 50)
        self.assertEqual(variants[0], base)
        self.assertIn("one continuous pane, only clear oval patches in condensation", variants[1])
        for value in variants[1:]:
            self.assertIn(shot["action"], value)
            self.assertIn(anchors["place"], value)
            self.assertIn(anchors["object"], value)
        hand_shot = {**shot, "action": "Fingers pressing fingerprint marks on the misty window"}
        actor_shot = {**shot, "visible_cast": ["person"]}
        marked_dry = {**shot, "action": "Fingertip marks visible on the dusty window"}
        for row in (hand_shot, actor_shot, marked_dry):
            self.assertFalse(any("only clear oval patches" in x
                for x in prompts(row, {**anchors, "person": "woman in a green coat"}, base, lambda _: True)))
        self.assertFalse(any("only clear oval patches" in x
            for x in prompts(shot, anchors, base, lambda s: len(s) <= len(base))))

    def test_technical_rejection_or_nonpositive_margin_retries(self):
        technical = dict(reasons=["near_duplicate"], score=12, semantic_score=None, semantic_margin=None)
        wrong = dict(reasons=[], score=12, semantic_score=25, semantic_margin=-.27)
        correct = dict(reasons=[], score=12, semantic_score=25, semantic_margin=.03)
        self.assertTrue(needs_retry([technical, wrong]))
        self.assertFalse(needs_retry([technical, wrong, correct]))
        self.assertEqual(failure_summary([technical, wrong]),
                         [{"technical":["near_duplicate"], "margin":None},
                          {"technical":[], "margin":-.27}])

    def test_small_subject_precedes_shared_scenery_in_first_alternative(self):
        shot = {"action": "Squared paper on a red mitten", "camera": "overhead view",
                "references": ["place"]}
        place = "snowy pine forest beside a timber hut"
        alt = prompts(shot, {"place":place}, "authored", lambda s: True)
        self.assertTrue(alt[1].startswith(shot["action"] + ", " + shot["camera"]))
        self.assertTrue(alt[1].endswith(place))
        self.assertNotEqual(alt[1], alt[2])
