"""Tests for the Habit Tracker (Days 1-2). Run: python3 -m unittest discover -s tests"""

import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from habit_tracker import Habit, HabitStore


class HabitTest(unittest.TestCase):
    def test_name_is_trimmed_and_category_lowercased(self):
        habit = Habit(name="  Morning workout ", category="Health")
        self.assertEqual(habit.name, "Morning workout")
        self.assertEqual(habit.category, "health")
        self.assertEqual(habit.frequency, "daily")

    def test_empty_name_rejected(self):
        with self.assertRaises(ValueError):
            Habit(name="   ")

    def test_bad_frequency_rejected(self):
        with self.assertRaises(ValueError):
            Habit(name="Read", frequency="monthly")


class HabitStoreTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "habits.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_add_and_reload(self):
        store = HabitStore(self.path)
        store.add("Read 20 pages", category="study")
        store.add("Morning workout", category="health")

        reloaded = HabitStore(self.path)
        self.assertEqual([h.name for h in reloaded.habits],
                         ["Read 20 pages", "Morning workout"])

    def test_duplicate_name_rejected_case_insensitively(self):
        store = HabitStore(self.path)
        store.add("Meditate")
        with self.assertRaises(ValueError):
            store.add("meditate")

    def test_mark_done_persists_and_is_idempotent(self):
        store = HabitStore(self.path)
        store.add("Read 20 pages")
        habit, newly = store.mark_done("read 20 pages", on=date(2026, 12, 26))
        self.assertTrue(newly)
        _, newly_again = store.mark_done("Read 20 pages", on=date(2026, 12, 26))
        self.assertFalse(newly_again)
        reloaded = HabitStore(self.path)
        self.assertEqual(reloaded.habits[0].completions, ["2026-12-26"])

    def test_mark_done_unknown_habit_rejected(self):
        store = HabitStore(self.path)
        with self.assertRaises(ValueError):
            store.mark_done("No such habit")


class StreakTest(unittest.TestCase):
    def test_daily_current_and_best_streak(self):
        habit = Habit(name="Workout", completions=[
            "2026-12-20", "2026-12-21",              # old run of 2
            "2026-12-24", "2026-12-25", "2026-12-26"  # current run of 3
        ])
        self.assertEqual(habit.current_streak(today=date(2026, 12, 26)), 3)
        self.assertEqual(habit.best_streak(), 3)

    def test_daily_streak_alive_when_done_yesterday_not_today(self):
        habit = Habit(name="Read", completions=["2026-12-24", "2026-12-25"])
        self.assertEqual(habit.current_streak(today=date(2026, 12, 26)), 2)

    def test_daily_streak_broken_after_a_missed_day(self):
        habit = Habit(name="Read", completions=["2026-12-23", "2026-12-24"])
        self.assertEqual(habit.current_streak(today=date(2026, 12, 26)), 0)
        self.assertEqual(habit.best_streak(), 2)

    def test_no_completions_means_zero_streaks(self):
        habit = Habit(name="New habit")
        self.assertEqual(habit.current_streak(today=date(2026, 12, 26)), 0)
        self.assertEqual(habit.best_streak(), 0)

    def test_weekly_streak_counts_weeks_not_days(self):
        # Two completions in one week still count as a single week.
        habit = Habit(name="Weekly review", frequency="weekly", completions=[
            "2026-12-07", "2026-12-09",  # week of Mon 7 Dec
            "2026-12-15",                # week of Mon 14 Dec
            "2026-12-21",                # week of Mon 21 Dec
        ])
        self.assertEqual(habit.current_streak(today=date(2026, 12, 26)), 3)
        self.assertEqual(habit.best_streak(), 3)

    def test_duplicate_and_unsorted_completions_are_normalised(self):
        habit = Habit(name="Read", completions=[
            "2026-12-26", "2026-12-25", "2026-12-26"])
        self.assertEqual(habit.completions, ["2026-12-25", "2026-12-26"])

    def test_invalid_completion_date_rejected(self):
        with self.assertRaises(ValueError):
            Habit(name="Read", completions=["26-12-2026"])


if __name__ == "__main__":
    unittest.main()
