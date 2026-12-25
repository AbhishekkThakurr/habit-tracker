# Habit Tracker

A small command-line habit tracker written in Python (standard library only).
Add daily or weekly habits, mark them done, and watch your streaks grow.
All data is stored locally in a plain JSON file (`habits.json`), so there is
no database to set up.

## Features

- Add habits with a category (health, study, ...) and a frequency (daily/weekly)
- List all habits in a clean table
- Duplicate habit names are rejected, input is validated
- Data persists between runs in `habits.json`

More features land day by day — see the build plan below.

## Usage

```bash
# Add habits
python3 habit_tracker.py add "Morning workout" --category health
python3 habit_tracker.py add "Read 20 pages" --category study
python3 habit_tracker.py add "Weekly review" --category planning --frequency weekly

# List habits
python3 habit_tracker.py list

# Use a different data file
python3 habit_tracker.py --file my_habits.json list
```

Example output:

```text
#   Habit                       Category      Frequency Since
--------------------------------------------------------------------
1   Morning workout             health        daily     2026-12-25
2   Read 20 pages               study         daily     2026-12-25
3   Weekly review               planning      weekly    2026-12-25
```

## Run the tests

```bash
python3 -m unittest discover -s tests -v
```

## Project structure

```text
habit_tracker.py          Core Habit model, JSON store and CLI
tests/test_habit_tracker.py   Unit tests
habits.json               Your data (created on first add, not committed)
```

## 7-day build plan

- [x] Day 1: Core `Habit` model, JSON storage, `add` and `list` commands, unit tests
- [ ] Day 2: Mark a habit done for today and calculate current/best streaks
- [ ] Day 3: Edit and delete habits, search by name or category
- [ ] Day 4: Weekly report — completion rate per habit and overall stats
- [ ] Day 5: "Due today" view and category filter for the list
- [ ] Day 6: Export habits and history to CSV, with a JSON backup command
- [ ] Day 7: Final polish, sample data, complete README and full test pass
