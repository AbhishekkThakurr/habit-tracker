# Habit Tracker

A small command-line habit tracker written in Python (standard library only).
Add daily or weekly habits, mark them done, and watch your streaks grow.
All data is stored locally in a plain JSON file (`habits.json`), so there is
no database to set up.

## Features

- Add habits with a category (health, study, ...) and a frequency (daily/weekly)
- List all habits in a clean table, with current and best streaks
- Mark a habit done for today (or a past date) — marking twice is safe
- Current and best streaks: daily habits count consecutive days, weekly
  habits count consecutive weeks (a streak stays alive until the current
  day/week ends)
- Edit a habit's name, category or frequency (history is kept), and
  delete habits you no longer track
- Search habits by partial name and/or category (case-insensitive)
- Weekly report: completion rate per habit for the current
  Monday-to-Sunday week, plus overall stats and the most consistent
  habit (a habit is never expected before the day it was created)
- "Due today" view: what still needs doing (a weekly habit is due
  until it is done once this week), with an all-done message when
  everything is complete
- Filter the list (and the due view) by category
- Export to CSV: a per-habit summary, or the full completion history
  (one row per completion) for spreadsheets
- JSON backup command (dated file name by default; never overwrites an
  existing backup unless you pass `--force`)
- Duplicate habit names are rejected, input is validated
- Data persists between runs in `habits.json`
- `sample` command seeds five example habits (with live streaks) so
  you can explore every command straight away; it never overwrites
  habits you already have
- A damaged data file gives a clear error with recovery options
  instead of a traceback

Built day by day over one week — see the build plan below.

## Usage

```bash
# New here? Seed sample habits and explore (safe to run twice)
python3 habit_tracker.py sample

# Add habits (optionally backdate the day a habit started)
python3 habit_tracker.py add "Morning workout" --category health
python3 habit_tracker.py add "Read 20 pages" --category study
python3 habit_tracker.py add "Weekly review" --category planning --frequency weekly
python3 habit_tracker.py add "Guitar practice" --category music --created-on 2026-12-01

# Mark a habit done (today, or a past date you forgot to log)
python3 habit_tracker.py done "Morning workout"
python3 habit_tracker.py done "Morning workout" --date 2026-12-25

# List habits (optionally one category), or just the streaks
python3 habit_tracker.py list
python3 habit_tracker.py list --category health
python3 habit_tracker.py streaks

# What is still due today (optionally one category, or a past date)
python3 habit_tracker.py due
python3 habit_tracker.py due --category study
python3 habit_tracker.py due --date 2026-12-28

# Edit a habit (only the fields you pass change), or delete one
python3 habit_tracker.py edit "Read 20 pages" --name "Read 30 pages"
python3 habit_tracker.py edit "Morning workout" --category fitness --frequency weekly
python3 habit_tracker.py delete "Evening walk"

# Search by partial name and/or category
python3 habit_tracker.py search read
python3 habit_tracker.py search --category health
python3 habit_tracker.py search walk --category health

# Weekly report (current week, or the week containing a given date)
python3 habit_tracker.py report
python3 habit_tracker.py report --date 2026-12-30

# Export to CSV (summary, or full history), and back up the JSON data
python3 habit_tracker.py export
python3 habit_tracker.py export history.csv --history
python3 habit_tracker.py backup
python3 habit_tracker.py backup my_backup.json --force

# Use a different data file
python3 habit_tracker.py --file my_habits.json list
```

Example output:

```text
Marked done: Morning workout on 2026-12-26. Current streak: 3 day(s), best: 3.

#   Habit                       Category      Frequency Streak  Best  Since
----------------------------------------------------------------------------------
1   Morning workout             health        daily     3       3     2026-12-24
2   Read 20 pages               study         daily     0       0     2026-12-24
3   Weekly review               planning      weekly    1       1     2026-12-24

Morning workout: current streak 3 days, best 3, 3 completion(s), done today

Weekly report: 2026-12-28 to 2027-01-03 (as of 2026-12-30)

Habit                       Category      Done      Rate    Streak  Best
--------------------------------------------------------------------------
Morning workout             health        2/3       66.7%   1       3
Read 20 pages               study         3/3       100.0%  3       3
Weekly review               planning      1/1       100.0%  1       1

Overall: 6/7 (85.7%) across 3 habit(s); 9 completion(s) all time.
Most consistent this week: Read 20 pages

Due today (2026-12-29):

#   Habit                       Category      Frequency Streak  Best
----------------------------------------------------------------------
1   Read 20 pages               study         daily     0       0
2   Weekly review               planning      weekly    0       0

2 of 3 habit(s) still to do today.

Added 5 sample habit(s): Morning workout, Read 20 pages, Evening walk, Weekly review, Meditate 10 minutes.
Try: python3 habit_tracker.py list, streaks, due and report.

Exported 3 habit(s) to habits_export.csv.
Exported 9 history row(s) to history.csv.
Backed up 3 habit(s) to habits_backup_2026-12-30.json.
```

## Run the tests

```bash
python3 -m unittest discover -s tests -v
```

## Project structure

```text
habit_tracker.py          Core Habit model, JSON store and CLI
tests/test_habit_tracker.py   54 unit tests (python3 -m unittest discover -s tests)
habits.json               Your data (created on first add, not committed)
.gitignore                Keeps data, exports, backups and bytecode local
```

## 7-day build plan

- [x] Day 1: Core `Habit` model, JSON storage, `add` and `list` commands, unit tests
- [x] Day 2: Mark a habit done for today and calculate current/best streaks
- [x] Day 3: Edit and delete habits, search by name or category
- [x] Day 4: Weekly report — completion rate per habit and overall stats
- [x] Day 5: "Due today" view and category filter for the list
- [x] Day 6: Export habits and history to CSV, with a JSON backup command
- [x] Day 7: Final polish, sample data, complete README and full test pass (54 tests)
