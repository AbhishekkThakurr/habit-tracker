#!/usr/bin/env python3
"""Habit Tracker - a small command-line habit tracker.

Day 1: core Habit model, JSON storage, and add/list commands.
Day 2: mark a habit done and calculate current/best streaks.
Day 3: edit and delete habits, search by name or category.
Day 4: weekly report with completion rates and overall stats.
Day 5: "due today" view and a category filter for the list.
Day 6: CSV export (summary and history) and a JSON backup command.
Day 7: sample data to explore with, friendlier errors for a damaged
data file, and a full test pass (see the 7-day build plan in README.md).
"""

import argparse
import csv
import json
import sys
from dataclasses import asdict, dataclass, field
from datetime import date, timedelta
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
        try:
            self.created_on = date.fromisoformat(str(self.created_on)).isoformat()
        except ValueError:
            raise ValueError(
                f"Invalid creation date: '{self.created_on}'. Use YYYY-MM-DD."
            )
        # Normalise completions: valid ISO dates, de-duplicated, sorted.
        parsed = set()
        for item in self.completions:
            try:
                parsed.add(date.fromisoformat(str(item)).isoformat())
            except ValueError:
                raise ValueError(f"Invalid completion date: '{item}'. Use YYYY-MM-DD.")
        self.completions = sorted(parsed)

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

    # --- Day 2: completions and streaks ---------------------------------

    def completion_dates(self):
        """Sorted list of dates on which the habit was completed."""
        return [date.fromisoformat(item) for item in self.completions]

    def is_done_on(self, on=None):
        on = on or date.today()
        return on.isoformat() in self.completions

    def mark_done(self, on=None):
        """Mark the habit done on a date (default today).

        Returns True if this is a new completion, False if it was
        already marked done for that date.
        """
        on = on or date.today()
        if on.isoformat() in self.completions:
            return False
        self.completions.append(on.isoformat())
        self.completions.sort()
        return True

    def _streak_units(self):
        """Dates that count as one streak unit.

        Daily habits count each calendar day. Weekly habits count each
        Monday-to-Sunday week that has at least one completion, so the
        unit is that week's Monday.
        """
        if self.frequency == "weekly":
            return sorted({d - timedelta(days=d.weekday())
                           for d in self.completion_dates()})
        return self.completion_dates()

    @property
    def _step(self):
        return timedelta(days=7) if self.frequency == "weekly" else timedelta(days=1)

    def current_streak(self, today=None):
        """Streak that is still alive today.

        A daily streak stays alive if the habit was done today or
        yesterday (today is not over yet). A weekly streak stays alive
        if it was done this week or last week.
        """
        today = today or date.today()
        units = set(self._streak_units())
        if self.frequency == "weekly":
            current = today - timedelta(days=today.weekday())
        else:
            current = today
        if current not in units:
            current -= self._step
            if current not in units:
                return 0
        streak = 0
        while current in units:
            streak += 1
            current -= self._step
        return streak

    def best_streak(self):
        """Longest streak the habit has ever had."""
        units = self._streak_units()
        if not units:
            return 0
        best = run = 1
        for previous, current in zip(units, units[1:]):
            run = run + 1 if current - previous == self._step else 1
            best = max(best, run)
        return best

    @property
    def streak_unit(self):
        return "week" if self.frequency == "weekly" else "day"

    # --- Day 4: weekly report -------------------------------------------

    @property
    def created_date(self):
        return date.fromisoformat(self.created_on)

    def weekly_stats(self, today=None):
        """Completion stats for the Monday-to-Sunday week containing today.

        Only the part of the week up to today counts, and a habit is
        never expected before the day it was created: a daily habit
        created on Wednesday is expected 3 times by Friday, not 5.
        A weekly habit is expected once in the week. Returns None if
        the habit did not exist yet on the reference date.
        """
        today = today or date.today()
        if self.created_date > today:
            return None
        week_start = today - timedelta(days=today.weekday())
        week_end = week_start + timedelta(days=6)
        first_expected = max(week_start, self.created_date)
        if self.frequency == "weekly":
            expected = 1
            done = 1 if any(week_start <= d <= today
                            for d in self.completion_dates()) else 0
        else:
            expected = (today - first_expected).days + 1
            done = sum(1 for d in self.completion_dates()
                       if first_expected <= d <= today)
        rate = round(100 * done / expected, 1) if expected else 0.0
        return {
            "name": self.name,
            "category": self.category,
            "frequency": self.frequency,
            "week_start": week_start.isoformat(),
            "week_end": week_end.isoformat(),
            "done": done,
            "expected": expected,
            "rate": rate,
            "current_streak": self.current_streak(today=today),
            "best_streak": self.best_streak(),
            "total_completions": len(self.completions),
        }

    # --- Day 5: due today ------------------------------------------------

    def is_due(self, today=None):
        """True if the habit still needs doing today.

        A daily habit is due until it is marked done today. A weekly
        habit is due until it has been done once in the current
        Monday-to-Sunday week. A habit created after today (for
        example when checking a past date) is never due.
        """
        today = today or date.today()
        if self.created_date > today:
            return False
        if self.frequency == "weekly":
            week_start = today - timedelta(days=today.weekday())
            return not any(week_start <= d <= today
                           for d in self.completion_dates())
        return not self.is_done_on(today)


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
        try:
            data = json.loads(text)
        except json.JSONDecodeError as error:
            raise ValueError(
                f"'{self.path}' is not valid JSON ({error.msg} at line "
                f"{error.lineno}). Fix it, restore a backup, or move it "
                "aside and start again."
            )
        if not isinstance(data, list) or not all(
                isinstance(item, dict) for item in data):
            raise ValueError(
                f"'{self.path}' should contain a JSON list of habits. "
                "Fix it, restore a backup, or move it aside."
            )
        try:
            return [Habit.from_dict(item) for item in data]
        except (KeyError, TypeError, ValueError) as error:
            raise ValueError(
                f"A habit in '{self.path}' is damaged: {error} "
                "Fix it, restore a backup, or move the file aside."
            )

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

    def add(self, name, category="general", frequency="daily",
            created_on=None):
        if self.find(name) is not None:
            raise ValueError(f"A habit named '{name.strip()}' already exists.")
        habit = Habit(name=name, category=category, frequency=frequency,
                      created_on=(created_on.isoformat()
                                  if isinstance(created_on, date)
                                  else created_on or date.today().isoformat()))
        self.habits.append(habit)
        self.save()
        return habit

    def mark_done(self, name, on=None):
        """Mark a habit done; returns (habit, newly_marked)."""
        habit = self.find(name)
        if habit is None:
            raise ValueError(f"No habit named '{name.strip()}'.")
        newly_marked = habit.mark_done(on)
        if newly_marked:
            self.save()
        return habit, newly_marked

    # --- Day 3: edit, delete and search ---------------------------------

    def edit(self, name, new_name=None, category=None, frequency=None):
        """Edit a habit's name, category and/or frequency.

        Only the fields passed are changed; the creation date and the
        completion history are always kept. Renaming to a name another
        habit already uses (case-insensitive) is rejected, as is an
        edit that changes nothing.
        """
        habit = self.find(name)
        if habit is None:
            raise ValueError(f"No habit named '{name.strip()}'.")
        if new_name is None and category is None and frequency is None:
            raise ValueError(
                "Nothing to edit: pass --name, --category or --frequency."
            )
        if new_name is not None:
            clash = self.find(new_name)
            if clash is not None and clash is not habit:
                raise ValueError(
                    f"A habit named '{new_name.strip()}' already exists."
                )
        # Rebuild through Habit so every validation rule still applies.
        updated = Habit(
            name=habit.name if new_name is None else new_name,
            category=habit.category if category is None else category,
            frequency=habit.frequency if frequency is None else frequency,
            created_on=habit.created_on,
            completions=list(habit.completions),
        )
        self.habits[self.habits.index(habit)] = updated
        self.save()
        return updated

    def delete(self, name):
        """Delete a habit (with its history); returns the removed habit."""
        habit = self.find(name)
        if habit is None:
            raise ValueError(f"No habit named '{name.strip()}'.")
        self.habits.remove(habit)
        self.save()
        return habit

    def search(self, term=None, category=None):
        """Find habits by partial name and/or category.

        Matching is case-insensitive and partial, so searching for
        "read" finds "Read 20 pages" and searching category "heal"
        finds every health habit. With neither argument, all habits
        are returned. When both are given, a habit must match both.
        """
        results = self.habits
        if term:
            wanted = term.strip().lower()
            results = [h for h in results if wanted in h.name.lower()]
        if category:
            wanted = category.strip().lower()
            results = [h for h in results if wanted in h.category]
        return list(results)

    # --- Day 5: category filter and due today ---------------------------

    def filter_by_category(self, category=None):
        """Habits in one category (case-insensitive, partial match).

        With no category, every habit is returned, so this doubles as
        the plain list. Partial matching matches `search`: filtering
        by "heal" finds the health habits.
        """
        if not category:
            return list(self.habits)
        wanted = category.strip().lower()
        return [h for h in self.habits if wanted in h.category]

    def due(self, today=None, category=None):
        """Habits still due today, optionally within one category."""
        today = today or date.today()
        return [h for h in self.filter_by_category(category)
                if h.is_due(today=today)]

    # --- Day 7: sample data ---------------------------------------------

    def seed_sample_data(self, today=None):
        """Add sample habits so a new user can explore every command.

        Completion dates are built relative to today, so the streaks,
        weekly report and due view always look alive whenever this is
        run. Habits that already exist (by name) are left untouched,
        so running it twice changes nothing. Returns the habits added.
        """
        today = today or date.today()
        monday = today - timedelta(days=today.weekday())

        def days_ago(*offsets):
            return [(today - timedelta(days=offset)).isoformat()
                    for offset in offsets]

        samples = [
            # A 3-day current streak (today done), best also 3.
            Habit(name="Morning workout", category="health",
                  created_on=days_ago(13)[0],
                  completions=days_ago(6, 5, 4, 2, 1, 0)),
            # A perfect 5-day streak.
            Habit(name="Read 20 pages", category="study",
                  created_on=days_ago(9)[0],
                  completions=days_ago(4, 3, 2, 1, 0)),
            # Done two days ago, so it shows up as due today.
            Habit(name="Evening walk", category="health",
                  created_on=days_ago(11)[0],
                  completions=days_ago(5, 3, 1)),
            # Weekly habit done last week and this week: streak of 2.
            Habit(name="Weekly review", category="planning",
                  frequency="weekly",
                  created_on=(monday - timedelta(days=14)).isoformat(),
                  completions=[(monday - timedelta(days=7)).isoformat(),
                               monday.isoformat()]),
            # Brand new, never completed yet.
            Habit(name="Meditate 10 minutes", category="mind",
                  created_on=today.isoformat()),
        ]
        added = [habit for habit in samples
                 if self.find(habit.name) is None]
        if added:
            self.habits.extend(added)
            self.save()
        return added

    # --- Day 6: CSV export and JSON backup ------------------------------

    def _check_output_path(self, path):
        """Resolve an export/backup target, refusing to clobber the data."""
        target = Path(path)
        if target.resolve() == self.path.resolve():
            raise ValueError(
                "Output file cannot be the data file itself "
                f"({self.path}); pick a different name.")
        target.parent.mkdir(parents=True, exist_ok=True)
        return target

    def export_csv(self, path, history=False):
        """Write habits to a CSV file; returns the number of data rows.

        Default: one summary row per habit (streaks, totals, last done).
        With history=True: one row per completion date, so the full
        history can be opened in a spreadsheet or imported elsewhere.
        A habit with no completions has no history rows.
        """
        target = self._check_output_path(path)
        rows = 0
        with target.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            if history:
                writer.writerow(["habit", "category", "frequency",
                                 "completed_on"])
                for habit in self.habits:
                    for completed in habit.completions:
                        writer.writerow([habit.name, habit.category,
                                         habit.frequency, completed])
                        rows += 1
            else:
                writer.writerow(["name", "category", "frequency",
                                 "created_on", "total_completions",
                                 "current_streak", "best_streak",
                                 "last_completed"])
                for habit in self.habits:
                    writer.writerow([
                        habit.name, habit.category, habit.frequency,
                        habit.created_on, len(habit.completions),
                        habit.current_streak(), habit.best_streak(),
                        habit.completions[-1] if habit.completions else "",
                    ])
                    rows += 1
        return rows

    def backup(self, path=None, force=False):
        """Write a JSON backup of all habits; returns the file written.

        Default name is habits_backup_YYYY-MM-DD.json (today's date).
        An existing backup is never overwritten unless force=True, so
        running backup twice in a day cannot silently lose the first.
        """
        if path is None:
            path = f"habits_backup_{date.today().isoformat()}.json"
        target = self._check_output_path(path)
        if target.exists() and not force:
            raise ValueError(
                f"'{target}' already exists; pass --force to overwrite it.")
        data = [habit.to_dict() for habit in self.habits]
        target.write_text(json.dumps(data, indent=2) + "\n",
                          encoding="utf-8")
        return target


def format_habits(habits):
    if not habits:
        return "No habits yet. Add one with: python3 habit_tracker.py add \"Read 20 pages\""
    lines = [f"{'#':<4}{'Habit':<28}{'Category':<14}{'Frequency':<10}"
             f"{'Streak':<8}{'Best':<6}Since"]
    lines.append("-" * 82)
    for index, habit in enumerate(habits, start=1):
        lines.append(
            f"{index:<4}{habit.name:<28}{habit.category:<14}"
            f"{habit.frequency:<10}{habit.current_streak():<8}"
            f"{habit.best_streak():<6}{habit.created_on}"
        )
    return "\n".join(lines)


def format_streaks(habits):
    if not habits:
        return "No habits yet. Add one with: python3 habit_tracker.py add \"Read 20 pages\""
    lines = []
    for habit in habits:
        current = habit.current_streak()
        best = habit.best_streak()
        unit = habit.streak_unit + ("" if current == 1 else "s")
        done_today = "done today" if habit.is_done_on() else "not done today"
        lines.append(
            f"{habit.name}: current streak {current} {unit}, "
            f"best {best}, {len(habit.completions)} completion(s), {done_today}"
        )
    return "\n".join(lines)


def build_weekly_report(habits, today=None):
    """Weekly report data: per-habit stats plus overall totals.

    Habits created after the reference date are left out. The overall
    rate is total done units over total expected units, so daily and
    weekly habits combine fairly (a weekly habit counts once).
    """
    today = today or date.today()
    rows = [stats for habit in habits
            if (stats := habit.weekly_stats(today=today)) is not None]
    total_done = sum(row["done"] for row in rows)
    total_expected = sum(row["expected"] for row in rows)
    week_start = today - timedelta(days=today.weekday())
    best = max(rows, key=lambda row: (row["rate"], row["done"]), default=None)
    return {
        "week_start": week_start.isoformat(),
        "week_end": (week_start + timedelta(days=6)).isoformat(),
        "as_of": today.isoformat(),
        "habits": rows,
        "total_habits": len(rows),
        "total_done": total_done,
        "total_expected": total_expected,
        "overall_rate": (round(100 * total_done / total_expected, 1)
                         if total_expected else 0.0),
        "total_completions": sum(row["total_completions"] for row in rows),
        "best_habit": best["name"] if best and best["done"] else None,
    }


def format_weekly_report(report):
    header = (f"Weekly report: {report['week_start']} to "
              f"{report['week_end']} (as of {report['as_of']})")
    if not report["habits"]:
        return header + "\nNo habits yet. Add one with: " \
            'python3 habit_tracker.py add "Read 20 pages"'
    lines = [header, ""]
    lines.append(f"{'Habit':<28}{'Category':<14}{'Done':<10}"
                 f"{'Rate':<8}{'Streak':<8}Best")
    lines.append("-" * 74)
    for row in report["habits"]:
        done = f"{row['done']}/{row['expected']}"
        rate = f"{row['rate']:.1f}%"
        lines.append(
            f"{row['name']:<28}{row['category']:<14}{done:<10}"
            f"{rate:<8}{row['current_streak']:<8}{row['best_streak']}"
        )
    lines.append("")
    lines.append(
        f"Overall: {report['total_done']}/{report['total_expected']} "
        f"({report['overall_rate']:.1f}%) across "
        f"{report['total_habits']} habit(s); "
        f"{report['total_completions']} completion(s) all time."
    )
    if report["best_habit"]:
        lines.append(f"Most consistent this week: {report['best_habit']}")
    return "\n".join(lines)


def format_due(due_habits, all_habits, today=None):
    """Render the "due today" view.

    `due_habits` is what still needs doing; `all_habits` is everything
    being tracked (after any category filter), used for the summary
    line. Habits created after `today` do not count either way.
    """
    today = today or date.today()
    tracked = [h for h in all_habits if h.created_date <= today]
    header = f"Due today ({today.isoformat()}):"
    if not tracked:
        return header + "\nNo habits yet. Add one with: " \
            'python3 habit_tracker.py add "Read 20 pages"'
    if not due_habits:
        return (header + f"\nAll done - every one of your "
                f"{len(tracked)} habit(s) is complete for today. "
                f"Nice work!")
    lines = [header, ""]
    lines.append(f"{'#':<4}{'Habit':<28}{'Category':<14}{'Frequency':<10}"
                 f"{'Streak':<8}Best")
    lines.append("-" * 70)
    for index, habit in enumerate(due_habits, start=1):
        lines.append(
            f"{index:<4}{habit.name:<28}{habit.category:<14}"
            f"{habit.frequency:<10}{habit.current_streak(today=today):<8}"
            f"{habit.best_streak()}"
        )
    lines.append("")
    lines.append(f"{len(due_habits)} of {len(tracked)} habit(s) "
                 f"still to do today.")
    return "\n".join(lines)


def parse_date(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"Invalid date '{text}'. Use YYYY-MM-DD.")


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
    add_parser.add_argument(
        "--created-on", type=parse_date, default=None,
        help="Date the habit started, YYYY-MM-DD (default: today)",
    )

    list_parser = subparsers.add_parser("list", help="List all habits")
    list_parser.add_argument(
        "--category", default=None,
        help="Only list habits in this category, e.g. 'health'")

    done_parser = subparsers.add_parser("done", help="Mark a habit done")
    done_parser.add_argument("name", help="Habit name, e.g. 'Morning workout'")
    done_parser.add_argument(
        "--date", type=parse_date, default=None,
        help="Date to mark done, YYYY-MM-DD (default: today)",
    )

    subparsers.add_parser("streaks", help="Show current and best streaks")

    edit_parser = subparsers.add_parser("edit", help="Edit a habit")
    edit_parser.add_argument("name", help="Current habit name")
    edit_parser.add_argument("--name", dest="new_name", default=None,
                             help="New habit name")
    edit_parser.add_argument("--category", default=None, help="New category")
    edit_parser.add_argument(
        "--frequency", default=None, choices=VALID_FREQUENCIES,
        help="New frequency",
    )

    delete_parser = subparsers.add_parser("delete", help="Delete a habit")
    delete_parser.add_argument("name", help="Habit name to delete")

    search_parser = subparsers.add_parser(
        "search", help="Search habits by name and/or category")
    search_parser.add_argument(
        "term", nargs="?", default=None,
        help="Partial habit name, e.g. 'read'")
    search_parser.add_argument(
        "--category", default=None,
        help="Partial category, e.g. 'health'")

    report_parser = subparsers.add_parser(
        "report", help="Weekly report: completion rates and overall stats")
    report_parser.add_argument(
        "--date", type=parse_date, default=None,
        help="Report the week containing this date, YYYY-MM-DD "
             "(default: current week)")

    due_parser = subparsers.add_parser(
        "due", help="Show habits still due today")
    due_parser.add_argument(
        "--category", default=None,
        help="Only show due habits in this category, e.g. 'health'")
    due_parser.add_argument(
        "--date", type=parse_date, default=None,
        help="Check what was due on this date, YYYY-MM-DD "
             "(default: today)")

    export_parser = subparsers.add_parser(
        "export", help="Export habits to a CSV file")
    export_parser.add_argument(
        "output", nargs="?", default="habits_export.csv",
        help="CSV file to write (default: habits_export.csv)")
    export_parser.add_argument(
        "--history", action="store_true",
        help="One row per completion date instead of a per-habit summary")

    backup_parser = subparsers.add_parser(
        "backup", help="Back up the JSON data to another file")
    backup_parser.add_argument(
        "output", nargs="?", default=None,
        help="Backup file (default: habits_backup_YYYY-MM-DD.json)")
    backup_parser.add_argument(
        "--force", action="store_true",
        help="Overwrite the backup file if it already exists")

    subparsers.add_parser(
        "sample", help="Add sample habits to explore the commands with")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        store = HabitStore(args.file)
        if args.command == "add":
            habit = store.add(args.name, category=args.category,
                              frequency=args.frequency,
                              created_on=args.created_on)
            print(f"Added habit: {habit.name} ({habit.category}, {habit.frequency})")
        elif args.command == "list":
            habits = store.filter_by_category(args.category)
            if args.category and not habits:
                print(f"No habits in category '{args.category.strip()}'.")
            else:
                print(format_habits(habits))
        elif args.command == "done":
            habit, newly_marked = store.mark_done(args.name, on=args.date)
            when = (args.date or date.today()).isoformat()
            if newly_marked:
                print(f"Marked done: {habit.name} on {when}. "
                      f"Current streak: {habit.current_streak()} "
                      f"{habit.streak_unit}(s), best: {habit.best_streak()}.")
            else:
                print(f"'{habit.name}' was already marked done on {when}.")
        elif args.command == "streaks":
            print(format_streaks(store.habits))
        elif args.command == "edit":
            habit = store.edit(args.name, new_name=args.new_name,
                               category=args.category,
                               frequency=args.frequency)
            print(f"Updated habit: {habit.name} "
                  f"({habit.category}, {habit.frequency})")
        elif args.command == "delete":
            habit = store.delete(args.name)
            print(f"Deleted habit: {habit.name} "
                  f"({len(habit.completions)} completion(s) removed)")
        elif args.command == "search":
            if not args.term and not args.category:
                print("Error: give a search term or --category.",
                      file=sys.stderr)
                return 1
            results = store.search(term=args.term, category=args.category)
            if not results:
                print("No habits matched your search.")
            else:
                print(format_habits(results))
        elif args.command == "report":
            print(format_weekly_report(
                build_weekly_report(store.habits, today=args.date)))
        elif args.command == "due":
            print(format_due(
                store.due(today=args.date, category=args.category),
                store.filter_by_category(args.category),
                today=args.date))
        elif args.command == "export":
            rows = store.export_csv(args.output, history=args.history)
            kind = "history row(s)" if args.history else "habit(s)"
            print(f"Exported {rows} {kind} to {args.output}.")
        elif args.command == "backup":
            written = store.backup(args.output, force=args.force)
            print(f"Backed up {len(store.habits)} habit(s) to {written}.")
        elif args.command == "sample":
            added = store.seed_sample_data()
            if added:
                print(f"Added {len(added)} sample habit(s): "
                      + ", ".join(habit.name for habit in added) + ".")
                print("Try: python3 habit_tracker.py list, "
                      "streaks, due and report.")
            else:
                print("Sample habits are already there; nothing added.")
    except (ValueError, OSError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
