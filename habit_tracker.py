#!/usr/bin/env python3
"""Habit Tracker - a small command-line habit tracker.

Day 1: core Habit model, JSON storage, and add/list commands.
Later days add streaks, editing, reports, reminders and CSV export
(see the 7-day build plan in README.md).
"""

import argparse
import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import date
from pathlib import Path

DEFAULT_DATA_FILE = Path("habits.json")
VALID_FREQUENCIES = ("daily", "weekly")


@dataclass
class Habit:
    """One habit the user wants to keep up."""

    name: str
    category: str = "general"
    frequency: str = "daily"
    created_on: str = field(default_factory=lambda: date.today().isoformat())
    # ISO dates (YYYY-MM-DD) on which the habit was completed.
    completions: list = field(default_factory=list)

    def __post_init__(self):
        self.name = self.name.strip()
        self.category = self.category.strip().lower() or "general"
        self.frequency = self.frequency.strip().lower()
        if not self.name:
            raise ValueError("Habit name cannot be empty.")
        if self.frequency not in VALID_FREQUENCIES:
            raise ValueError(
                f"Frequency must be one of {VALID_FREQUENCIES}, got '{self.frequency}'."
            )

    @classmethod
    def from_dict(cls, data):
        return cls(
            name=data["name"],
            category=data.get("category", "general"),
            frequency=data.get("frequency", "daily"),
            created_on=data.get("created_on", date.today().isoformat()),
            completions=list(data.get("completions", [])),
        )

    def to_dict(self):
        return asdict(self)


class HabitStore:
    """Loads and saves habits as JSON in a single file."""

    def __init__(self, path=DEFAULT_DATA_FILE):
        self.path = Path(path)
        self.habits = self._load()

    def _load(self):
        if not self.path.exists():
            return []
        text = self.path.read_text(encoding="utf-8").strip()
        if not text:
            return []
        return [Habit.from_dict(item) for item in json.loads(text)]

    def save(self):
        data = [habit.to_dict() for habit in self.habits]
        self.path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")

    def find(self, name):
        """Return the habit with this name (case-insensitive), or None."""
        wanted = name.strip().lower()
        for habit in self.habits:
            if habit.name.lower() == wanted:
                return habit
        return None

    def add(self, name, category="general", frequency="daily"):
        if self.find(name) is not None:
            raise ValueError(f"A habit named '{name.strip()}' already exists.")
        habit = Habit(name=name, category=category, frequency=frequency)
        self.habits.append(habit)
        self.save()
        return habit


def format_habits(habits):
    if not habits:
        return "No habits yet. Add one with: python3 habit_tracker.py add \"Read 20 pages\""
    lines = [f"{'#':<4}{'Habit':<28}{'Category':<14}{'Frequency':<10}Since"]
    lines.append("-" * 68)
    for index, habit in enumerate(habits, start=1):
        lines.append(
            f"{index:<4}{habit.name:<28}{habit.category:<14}"
            f"{habit.frequency:<10}{habit.created_on}"
        )
    return "\n".join(lines)


def build_parser():
    parser = argparse.ArgumentParser(description="Track daily and weekly habits.")
    parser.add_argument(
        "--file", default=str(DEFAULT_DATA_FILE), help="JSON data file (default: habits.json)"
    )
    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Add a new habit")
    add_parser.add_argument("name", help="Habit name, e.g. 'Morning workout'")
    add_parser.add_argument("--category", default="general", help="e.g. health, study")
    add_parser.add_argument(
        "--frequency", default="daily", choices=VALID_FREQUENCIES,
        help="How often the habit should be done",
    )

    subparsers.add_parser("list", help="List all habits")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    store = HabitStore(args.file)
    try:
        if args.command == "add":
            habit = store.add(args.name, category=args.category, frequency=args.frequency)
            print(f"Added habit: {habit.name} ({habit.category}, {habit.frequency})")
        elif args.command == "list":
            print(format_habits(store.habits))
    except ValueError as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
