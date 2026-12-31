"""Tests for the Habit Tracker (Days 1-7). Run: python3 -m unittest discover -s tests"""

import csv
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from habit_tracker import (Habit, HabitStore, build_weekly_report,
                           format_due, main)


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


class WeeklyReportTest(unittest.TestCase):
    # Week under test: Mon 2026-12-28 to Sun 2027-01-03.
    def test_daily_rate_counts_only_days_up_to_today(self):
        habit = Habit(name="Workout", created_on="2026-12-21", completions=[
            "2026-12-27",                    # last week: not counted
            "2026-12-28", "2026-12-30",      # Mon and Wed this week
        ])
        stats = habit.weekly_stats(today=date(2026, 12, 30))  # Wednesday
        self.assertEqual(stats["week_start"], "2026-12-28")
        self.assertEqual(stats["week_end"], "2027-01-03")
        self.assertEqual((stats["done"], stats["expected"]), (2, 3))
        self.assertEqual(stats["rate"], 66.7)

    def test_habit_created_midweek_is_not_expected_before_creation(self):
        habit = Habit(name="Read", created_on="2026-12-30",
                      completions=["2026-12-30", "2027-01-01"])
        stats = habit.weekly_stats(today=date(2027, 1, 1))  # Friday
        self.assertEqual((stats["done"], stats["expected"]), (2, 3))
        self.assertEqual(stats["rate"], 66.7)

    def test_weekly_habit_expected_once_per_week(self):
        done = Habit(name="Review", frequency="weekly",
                     created_on="2026-12-21",
                     completions=["2026-12-29", "2026-12-31"])
        stats = done.weekly_stats(today=date(2027, 1, 1))
        self.assertEqual((stats["done"], stats["expected"], stats["rate"]),
                         (1, 1, 100.0))
        pending = Habit(name="Review", frequency="weekly",
                        created_on="2026-12-21",
                        completions=["2026-12-22"])  # last week only
        stats = pending.weekly_stats(today=date(2027, 1, 1))
        self.assertEqual((stats["done"], stats["rate"]), (0, 0.0))

    def test_future_completions_do_not_count(self):
        habit = Habit(name="Read", created_on="2026-12-28",
                      completions=["2027-01-02"])  # Saturday, after Wed
        stats = habit.weekly_stats(today=date(2026, 12, 30))
        self.assertEqual((stats["done"], stats["expected"]), (0, 3))

    def test_overall_report_combines_daily_and_weekly(self):
        habits = [
            Habit(name="Workout", created_on="2026-12-21",
                  completions=["2026-12-28", "2026-12-29"]),
            Habit(name="Review", frequency="weekly",
                  created_on="2026-12-21", completions=["2026-12-29"]),
            Habit(name="Future habit", created_on="2027-01-05"),
        ]
        report = build_weekly_report(habits, today=date(2026, 12, 30))
        self.assertEqual(report["total_habits"], 2)  # future habit excluded
        self.assertEqual((report["total_done"],
                          report["total_expected"]), (3, 4))
        self.assertEqual(report["overall_rate"], 75.0)
        self.assertEqual(report["total_completions"], 3)
        self.assertEqual(report["best_habit"], "Review")

    def test_empty_report(self):
        report = build_weekly_report([], today=date(2026, 12, 30))
        self.assertEqual(report["habits"], [])
        self.assertEqual(report["overall_rate"], 0.0)
        self.assertIsNone(report["best_habit"])


class DueTodayTest(unittest.TestCase):
    # Reference day: Wednesday 2026-12-30, week Mon 28 Dec - Sun 3 Jan.
    TODAY = date(2026, 12, 30)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "habits.json"
        self.store = HabitStore(self.path)
        # Fixed creation dates, well before TODAY, so the tests pass on
        # any run date (defaulting to the real today broke them once
        # the calendar moved past the reference day).
        self.store.add("Morning workout", category="health",
                       created_on="2026-12-21")
        self.store.add("Read 20 pages", category="study",
                       created_on="2026-12-21")
        self.store.add("Weekly review", category="planning",
                       frequency="weekly", created_on="2026-12-21")
        self.store.add("Evening walk", category="health",
                       created_on="2026-12-21")

    def tearDown(self):
        self.tmp.cleanup()

    def test_daily_habit_due_until_done_today(self):
        habit = Habit(name="Workout", created_on="2026-12-28",
                      completions=["2026-12-29"])
        self.assertTrue(habit.is_due(today=self.TODAY))
        habit.mark_done(self.TODAY)
        self.assertFalse(habit.is_due(today=self.TODAY))

    def test_weekly_habit_due_until_done_this_week(self):
        habit = Habit(name="Review", frequency="weekly",
                      created_on="2026-12-21",
                      completions=["2026-12-22"])  # last week only
        self.assertTrue(habit.is_due(today=self.TODAY))
        habit.mark_done(date(2026, 12, 28))  # Monday this week
        self.assertFalse(habit.is_due(today=self.TODAY))

    def test_habit_created_after_today_is_never_due(self):
        habit = Habit(name="Future", created_on="2027-01-05")
        self.assertFalse(habit.is_due(today=self.TODAY))

    def test_due_lists_only_unfinished_habits(self):
        self.store.mark_done("Morning workout", on=self.TODAY)
        self.store.mark_done("Weekly review", on=date(2026, 12, 28))
        self.assertEqual(
            [h.name for h in self.store.due(today=self.TODAY)],
            ["Read 20 pages", "Evening walk"])

    def test_category_filter_for_list(self):
        self.assertEqual(
            [h.name for h in self.store.filter_by_category("HEALTH")],
            ["Morning workout", "Evening walk"])
        self.assertEqual(len(self.store.filter_by_category()), 4)
        self.assertEqual(self.store.filter_by_category("music"), [])

    def test_due_can_be_filtered_by_category(self):
        self.store.mark_done("Morning workout", on=self.TODAY)
        self.assertEqual(
            [h.name for h in self.store.due(today=self.TODAY,
                                            category="health")],
            ["Evening walk"])

    def test_format_due_all_done(self):
        for habit in self.store.habits:
            self.store.mark_done(habit.name, on=self.TODAY)
        text = format_due(self.store.due(today=self.TODAY),
                          self.store.habits, today=self.TODAY)
        self.assertIn("All done", text)

    def test_format_due_shows_remaining_count(self):
        self.store.mark_done("Morning workout", on=self.TODAY)
        text = format_due(self.store.due(today=self.TODAY),
                          self.store.habits, today=self.TODAY)
        self.assertIn("3 of 4 habit(s) still to do today.", text)
        self.assertIn("Read 20 pages", text)
        self.assertNotIn("Morning workout", text.split("still to do")[0]
                         .splitlines()[-1])


class ExportBackupTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.store = HabitStore(self.dir / "habits.json")
        self.store.add("Morning workout", category="health")
        self.store.add("Read, then sleep", category="study")
        self.store.mark_done("Morning workout", on=date(2026, 12, 29))
        self.store.mark_done("Morning workout", on=date(2026, 12, 30))

    def tearDown(self):
        self.tmp.cleanup()

    def read_csv(self, path):
        with path.open(newline="", encoding="utf-8") as handle:
            return list(csv.reader(handle))

    def test_export_summary_one_row_per_habit(self):
        out = self.dir / "export.csv"
        self.assertEqual(self.store.export_csv(out), 2)
        rows = self.read_csv(out)
        self.assertEqual(rows[0], ["name", "category", "frequency",
                                   "created_on", "total_completions",
                                   "current_streak", "best_streak",
                                   "last_completed"])
        workout, reading = rows[1], rows[2]
        self.assertEqual(workout[0], "Morning workout")
        self.assertEqual(workout[4], "2")          # total completions
        self.assertEqual(workout[7], "2026-12-30")  # last completed
        # A comma in the name survives the CSV round-trip.
        self.assertEqual(reading[0], "Read, then sleep")
        self.assertEqual(reading[4], "0")
        self.assertEqual(reading[7], "")

    def test_export_history_one_row_per_completion(self):
        out = self.dir / "history.csv"
        self.assertEqual(self.store.export_csv(out, history=True), 2)
        rows = self.read_csv(out)
        self.assertEqual(rows[0], ["habit", "category", "frequency",
                                   "completed_on"])
        self.assertEqual(rows[1:], [
            ["Morning workout", "health", "daily", "2026-12-29"],
            ["Morning workout", "health", "daily", "2026-12-30"],
        ])  # the never-completed habit has no history rows

    def test_export_creates_parent_folders(self):
        out = self.dir / "exports" / "2026" / "habits.csv"
        self.store.export_csv(out)
        self.assertTrue(out.exists())

    def test_export_and_backup_refuse_to_clobber_data_file(self):
        with self.assertRaises(ValueError):
            self.store.export_csv(self.dir / "habits.json")
        with self.assertRaises(ValueError):
            self.store.backup(self.dir / "habits.json", force=True)
        # The data file is untouched.
        self.assertEqual(len(HabitStore(self.dir / "habits.json").habits), 2)

    def test_backup_round_trips_through_habit_store(self):
        out = self.dir / "backup.json"
        written = self.store.backup(out)
        self.assertEqual(written, out)
        restored = HabitStore(out)
        self.assertEqual([h.name for h in restored.habits],
                         ["Morning workout", "Read, then sleep"])
        self.assertEqual(restored.habits[0].completions,
                         ["2026-12-29", "2026-12-30"])
        self.assertEqual(json.loads(out.read_text())[0]["category"],
                         "health")

    def test_backup_refuses_overwrite_without_force(self):
        out = self.dir / "backup.json"
        self.store.backup(out)
        with self.assertRaises(ValueError):
            self.store.backup(out)
        self.store.backup(out, force=True)  # must not raise

    def test_backup_default_name_is_dated(self):
        import os
        previous = os.getcwd()
        os.chdir(self.dir)
        try:
            written = self.store.backup()
        finally:
            os.chdir(previous)
        self.assertEqual(written.name,
                         f"habits_backup_{date.today().isoformat()}.json")
        self.assertTrue((self.dir / written.name).exists())


class SampleDataTest(unittest.TestCase):
    # Thursday 2026-12-31; its week starts Monday 2026-12-28.
    TODAY = date(2026, 12, 31)

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "habits.json"
        self.store = HabitStore(self.path)

    def tearDown(self):
        self.tmp.cleanup()

    def test_seed_adds_five_habits_with_live_streaks(self):
        added = self.store.seed_sample_data(today=self.TODAY)
        self.assertEqual(len(added), 5)
        workout = self.store.find("Morning workout")
        self.assertEqual(workout.current_streak(today=self.TODAY), 3)
        self.assertEqual(workout.best_streak(), 3)
        reading = self.store.find("Read 20 pages")
        self.assertEqual(reading.current_streak(today=self.TODAY), 5)
        review = self.store.find("Weekly review")
        self.assertEqual(review.current_streak(today=self.TODAY), 2)
        # The walk and the new meditation habit are due; the rest are not.
        self.assertEqual(
            [h.name for h in self.store.due(today=self.TODAY)],
            ["Evening walk", "Meditate 10 minutes"])
        # Everything persisted.
        self.assertEqual(len(HabitStore(self.path).habits), 5)

    def test_seed_is_idempotent(self):
        self.store.seed_sample_data(today=self.TODAY)
        self.assertEqual(self.store.seed_sample_data(today=self.TODAY), [])
        self.assertEqual(len(self.store.habits), 5)

    def test_seed_never_overwrites_an_existing_habit(self):
        self.store.add("Morning workout", category="fitness")
        added = self.store.seed_sample_data(today=self.TODAY)
        self.assertEqual(len(added), 4)
        mine = self.store.find("Morning workout")
        self.assertEqual(mine.category, "fitness")
        self.assertEqual(mine.completions, [])

    def test_sample_command_via_cli(self):
        self.assertEqual(main(["--file", str(self.path), "sample"]), 0)
        self.assertEqual(len(HabitStore(self.path).habits), 5)
        # A second run adds nothing and still succeeds.
        self.assertEqual(main(["--file", str(self.path), "sample"]), 0)
        self.assertEqual(len(HabitStore(self.path).habits), 5)


class PolishTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.path = Path(self.tmp.name) / "habits.json"

    def tearDown(self):
        self.tmp.cleanup()

    def test_invalid_creation_date_rejected(self):
        with self.assertRaises(ValueError):
            Habit(name="Read", created_on="31-12-2026")

    def test_add_can_backdate_creation(self):
        store = HabitStore(self.path)
        habit = store.add("Read", created_on=date(2026, 12, 1))
        self.assertEqual(habit.created_on, "2026-12-01")
        self.assertEqual(HabitStore(self.path).habits[0].created_on,
                         "2026-12-01")

    def test_corrupt_json_gives_a_friendly_error(self):
        self.path.write_text("{not json", encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            HabitStore(self.path)
        self.assertIn("not valid JSON", str(caught.exception))
        # And the CLI reports it instead of crashing with a traceback.
        self.assertEqual(main(["--file", str(self.path), "list"]), 1)

    def test_wrong_json_shape_rejected(self):
        self.path.write_text('{"name": "Read"}', encoding="utf-8")
        with self.assertRaises(ValueError):
            HabitStore(self.path)
        self.path.write_text('[{"category": "study"}]', encoding="utf-8")
        with self.assertRaises(ValueError) as caught:
            HabitStore(self.path)
        self.assertIn("damaged", str(caught.exception))


if __name__ == "__main__":
    unittest.main()
