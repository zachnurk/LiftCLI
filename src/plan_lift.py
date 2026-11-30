"""Plan today's lift.
Run from the repo folder: python3 liftcli.py
or: python3 -m src.plan_lift [--day NAME] [--sleep HOURS] [--input-dir DIR]
[--output-dir DIR]

Extract (src/extract/), transform (src/transform/, rules in rules.py), write
(src/write/). Training settings live in config.toml, credentials and LIFTING_DIR
in .env. Sources for every rule are in docs/references.bib."""

import argparse
import sys
from datetime import date, datetime
from pathlib import Path

from src.extract.google_health import fetch_sleep_hours
from src.extract.lift_notes import (
    read_adjustments,
    read_day_heading,
    read_lift_history,
    read_sleep_property,
)
from src.settings import LIFTING_DIR, LIFTING_SPLIT
from src.transform.plan import build_plan
from src.write.note import write_note
from src.write.report import box_table, print_report

BANNER = r"""
+----------------------------------------------------+
|                                                    |
|    _     ___ _____ _____    ____ _     ___         |
|   | |   |_ _|  ___|_   _|  / ___| |   |_ _|        |
|   | |    | || |_    | |   | |   | |    | |         |
|   | |___ | ||  _|   | |   | |___| |___ | |         |
|   |_____|___|_|     |_|    \____|_____|___|        |
|                                                    |
|   Plans today's lift from past sessions and sleep  |
|   Tool by Zachary Nurkiewicz                       |
|   Sources: docs/references.bib                     |
|                                                    |
+----------------------------------------------------+
"""

argument_parser = argparse.ArgumentParser(description="Plan today's lift.")
argument_parser.add_argument(
    "--input-dir",
    type=Path,
    help="folder of past lift notes (YYYY-MM/YYYY-MM-DD.md); default: "
    "LIFTING_DIR in .env, asks if that's unset",
)
argument_parser.add_argument(
    "--output-dir",
    type=Path,
    help="folder to write today's note into, under YYYY-MM/ "
    "(default: the input folder)",
)
argument_parser.add_argument(
    "--sleep",
    type=float,
    help="hours slept last night; skips Google Health and the sleep property",
)
argument_parser.add_argument(
    "--day",
    help="plan from the newest note with this # heading, e.g. Lower "
    "(default: the newest note)",
)
argument_parser.add_argument(
    "--split",
    help="split folder inside each month, e.g. 'PPL 2x'; asks if left out",
)
parsed_arguments = argument_parser.parse_args()


def ask(question_text):
    """input(), but "" (take the default) when nobody is at the terminal, so
    scripts and agents that run this never hang."""
    if not sys.stdin.isatty():
        return ""
    try:
        return input(question_text).strip()
    except (EOFError, KeyboardInterrupt):
        sys.exit("\nCancelled.")


if sys.stdout.isatty():
    print("\033[2J\033[3J\033[H", end="")  # clear the screen
print(BANNER)
current_date = datetime.now().astimezone().date()
plan_date = None
while plan_date is None:
    typed_date_text = ask(f"Date to plan (Enter for {current_date}): ")
    if not typed_date_text:
        plan_date = current_date
    else:
        try:
            plan_date = date.fromisoformat(typed_date_text)
        except ValueError:
            print("Use YYYY-MM-DD, e.g. 2026-12-01.")
# The folder is the whole lifting folder, not a month or split: the script finds
# YYYY-MM/<split>/ inside it. With LIFTING_DIR set it's asked after the split,
# where Enter keeps LIFTING_DIR. Without one it's asked first, since the split
# list comes from it.
input_dir = parsed_arguments.input_dir or LIFTING_DIR
folder_still_to_ask = parsed_arguments.input_dir is None and input_dir is not None
while input_dir is None:
    typed_dir_text = ask("Lift notes folder: ")
    if typed_dir_text:
        input_dir = Path(typed_dir_text.strip("'\""))
    elif not sys.stdin.isatty():
        sys.exit("No notes folder. Pass --input-dir or set LIFTING_DIR in .env.")
input_dir = input_dir.expanduser()
if not input_dir.is_dir():
    sys.exit(f"{input_dir} is not a folder.")

# Splits are the folders inside each month: YYYY-MM/<split>/YYYY-MM-DD.md.
split_names = sorted({path.parent.name for path in input_dir.glob("*/*/*.md")})
if not split_names:
    sys.exit(
        f"No notes in {input_dir} are in a split folder. Put each note in "
        "YYYY-MM/<split>/YYYY-MM-DD.md, e.g. 2026-11/PPL/2026-11-30.md."
    )
# Enter picks LIFTING_SPLIT, or the only split if there's just one.
default_split_name = LIFTING_SPLIT if LIFTING_SPLIT in split_names else None
if len(split_names) == 1:
    default_split_name = split_names[0]
split_name = parsed_arguments.split
if split_name is None:
    split_menu_rows = [
        (
            split_number,
            listed_split_name
            + (" (default)" if listed_split_name == default_split_name else ""),
        )
        for split_number, listed_split_name in enumerate(split_names, start=1)
    ]
    print(f"\nSplits:\n\n{box_table(('#', 'Split'), split_menu_rows)}\n")
while split_name is None:
    typed_split_text = ask("Pick a split by number: ")
    if not typed_split_text and default_split_name:
        split_name = default_split_name
    elif typed_split_text.isdigit() and 1 <= int(typed_split_text) <= len(split_names):
        split_name = split_names[int(typed_split_text) - 1]
    elif not sys.stdin.isatty():
        sys.exit("No split picked. Pass --split or set LIFTING_SPLIT in .env.")
if folder_still_to_ask:
    typed_dir_text = ask(f"Lift notes folder (Enter for {input_dir}): ")
    if typed_dir_text:
        input_dir = Path(typed_dir_text.strip("'\"")).expanduser()
        if not input_dir.is_dir():
            sys.exit(f"{input_dir} is not a folder.")
output_dir = (parsed_arguments.output_dir or input_dir).expanduser()
print("-" * 54)

plan_date_text = plan_date.isoformat()
today_note_path = output_dir / plan_date_text[:7] / split_name / f"{plan_date_text}.md"
today_note_has_plan = (
    today_note_path.exists() and "| Exercise |" in today_note_path.read_text()
)
if today_note_has_plan:
    print(f"Warning: {today_note_path} already has a plan. It will be overwritten.")
    if not sys.stdin.isatty():
        sys.exit("Nobody at the terminal to confirm, so nothing was written.")
    ask("Press Enter to overwrite it, or Ctrl+C to cancel: ")

history_by_exercise, exercise_order, past_note_paths, template_note_path = (
    read_lift_history(plan_date_text, input_dir, split_name, parsed_arguments.day)
)
if not past_note_paths:
    sys.exit(f"No past lift notes in {input_dir}. Log one session first.")
if template_note_path is None:
    sys.exit(f"No past note in {input_dir} has the heading # {parsed_arguments.day}.")
if not exercise_order:
    sys.exit(f"{template_note_path} has no exercise rows to plan from.")
template_note_text = template_note_path.read_text()
day_heading = read_day_heading(template_note_text) or "Lift"
sleep_hours = parsed_arguments.sleep
sleep_source = "--sleep"
# Google Health only knows last night, so it's skipped for other dates.
if sleep_hours is None and plan_date == current_date:
    sleep_hours = fetch_sleep_hours()
    sleep_source = "Google Health"
if sleep_hours is None:
    sleep_hours = read_sleep_property(today_note_path)
    sleep_source = "sleep property"
if sleep_hours is None:
    print("Sleep: not logged, sleep rules skipped.")
else:
    print(f"Sleep: {sleep_hours:g}h from {sleep_source}.")

note_rows, report_rows, skipped_exercises, go_easy = build_plan(
    history_by_exercise,
    exercise_order,
    sleep_hours,
    read_adjustments(template_note_text),
)

write_note(
    today_note_path,
    day_heading,
    note_rows,
    sleep_hours,
    skipped_exercises,
    go_easy,
)
print_report(today_note_path, report_rows)
