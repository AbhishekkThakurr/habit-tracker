"""Tests for the Habit Tracker core (Day 1). Run: python3 -m unittest discover -s tests"""

import sys
import tempfile
import unittest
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


if __name__ == "__main__":
    unittest.main()
