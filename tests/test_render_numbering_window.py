import datetime as dt
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import render


class NumberingWindowTest(unittest.TestCase):
    def test_same_day_unpublished_morning_counts_only_until_recovery_closes(self):
        day = dt.date(2026, 12, 14)
        with tempfile.TemporaryDirectory() as temp, patch.object(render, 'BASE', Path(temp)):
            self.assertTrue(render.evening_can_anticipate_morning(
                day, dt.datetime.fromisoformat('2026-12-14T13:59:59+00:00')))
            self.assertFalse(render.evening_can_anticipate_morning(
                day, dt.datetime.fromisoformat('2026-12-14T14:00:00+00:00')))
            self.assertTrue(render.evening_can_anticipate_morning(
                day + dt.timedelta(days=1), dt.datetime.fromisoformat('2026-12-14T21:00:00+00:00')))
