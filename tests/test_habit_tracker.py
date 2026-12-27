"""Tests for the Habit Tracker (Days 1-3). Run: python3 -m unittest discover -s tests"""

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


class EditDeleteSearchTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "habits.json"
        self.store = HabitStore(self.path)
        self.store.add("Morning workout", category="health")
        self.store.add("Read 20 pages", category="study")
        self.store.add("Evening walk", category="health")

    def tearDown(self):
        self.tmp.cleanup()

    def test_edit_renames_and_keeps_history(self):
        self.store.mark_done("Read 20 pages", on=date(2026, 12, 26))
        updated = self.store.edit("read 20 pages", new_name="Read 30 pages",
                                  category="Learning", frequency="weekly")
        self.assertEqual(updated.name, "Read 30 pages")
        self.assertEqual(updated.category, "learning")
        self.assertEqual(updated.frequency, "weekly")
        self.assertEqual(updated.completions, ["2026-12-26"])
        reloaded = HabitStore(self.path)
        self.assertIsNotNone(reloaded.find("Read 30 pages"))
        self.assertIsNone(reloaded.find("Read 20 pages"))

    def test_edit_only_one_field_leaves_the_rest(self):
        updated = self.store.edit("Morning workout", category="fitness")
        self.assertEqual(updated.name, "Morning workout")
        self.assertEqual(updated.category, "fitness")
        self.assertEqual(updated.frequency, "daily")

    def test_edit_to_an_existing_name_rejected(self):
        with self.assertRaises(ValueError):
            self.store.edit("Evening walk", new_name="morning workout")

    def test_edit_with_no_changes_rejected(self):
        with self.assertRaises(ValueError):
            self.store.edit("Morning workout")

    def test_edit_unknown_habit_rejected(self):
        with self.assertRaises(ValueError):
            self.store.edit("No such habit", category="health")

    def test_delete_removes_and_persists(self):
        removed = self.store.delete("evening walk")
        self.assertEqual(removed.name, "Evening walk")
        self.assertEqual([h.name for h in HabitStore(self.path).habits],
                         ["Morning workout", "Read 20 pages"])

    def test_delete_unknown_habit_rejected(self):
        with self.assertRaises(ValueError):
            self.store.delete("No such habit")

    def test_search_by_partial_name_case_insensitively(self):
        self.assertEqual([h.name for h in self.store.search(term="READ")],
                         ["Read 20 pages"])

    def test_search_by_category(self):
        self.assertEqual(
            [h.name for h in self.store.search(category="health")],
            ["Morning workout", "Evening walk"])

    def test_search_name_and_category_must_both_match(self):
        self.assertEqual(
            [h.name for h in self.store.search(term="walk",
                                               category="health")],
            ["Evening walk"])
        self.assertEqual(self.store.search(term="walk", category="study"),
                         [])

    def test_search_with_no_match_returns_empty(self):
        self.assertEqual(self.store.search(term="swim"), [])


if __name__ == "__main__":
    unittest.main()
