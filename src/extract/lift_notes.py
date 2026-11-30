"""Extract: past sessions and today's exercise order from the lift notes."""

import re

from src.settings import SESSIONS_WITHOUT_REP_GAIN_BEFORE_STALL_DROP

# Exercise | Set | Weight | Reps | RIR, then an optional Adj. column. Older
# notes have only the first five columns. Stray letters stuck to a weight or
# reps number are typos and skipped, so "a87.5" reads as 87.5.
LIFT_ROW_PATTERN = re.compile(
    r"^\|([^|]+)\|\s*(\d+)\s*"
    r"\|\s*[A-Za-z]*([\d.]*)[A-Za-z]*\s*"
    r"\|\s*[A-Za-z]*(\d*)[A-Za-z]*\s*"
    r"\|[^|]*\|(?:([^|\n]*)\|)?",
    re.MULTILINE,
)
# Machine setting written after the name in older notes, e.g. "Incline (7)".
EXERCISE_ADJUSTMENT_SUFFIX_PATTERN = re.compile(r"^(.*?)\s*\(([^)]*)\)$")
# Frontmatter line holding hours slept, e.g. "sleep: 7.2".
SLEEP_PROPERTY_PATTERN = re.compile(r"^sleep:\s*([\d.]+)\s*$", re.MULTILINE)
# The note's day name, e.g. "# Upper".
DAY_HEADING_PATTERN = re.compile(r"^# (.+)$", re.MULTILINE)
# Row plan_lift adds at the end of every note, so it's not an exercise.
END_TIME_ROW_EXERCISE = "Jot End Time"


def read_lift_rows(note_text):
    """Return the note's exercise rows as ((exercise, set number), weight, reps,
    adjustment), all strings, blank if not logged. The adjustment comes from the
    Adj. column, or from a "(7)" after the name in older notes, which is then
    cut from the name."""
    lift_rows = []
    for (
        exercise,
        set_number,
        weight,
        reps,
        adjustment,
    ) in LIFT_ROW_PATTERN.findall(note_text):
        exercise_name = exercise.strip()
        adjustment = adjustment.strip()
        suffix_match = EXERCISE_ADJUSTMENT_SUFFIX_PATTERN.match(exercise_name)
        if suffix_match:
            exercise_name = suffix_match.group(1)
            adjustment = adjustment or suffix_match.group(2).strip()
        if exercise_name != END_TIME_ROW_EXERCISE:
            lift_rows.append(
                ((exercise_name, int(set_number)), weight, reps, adjustment)
            )
    return lift_rows


def read_adjustments(note_text):
    """Return {(exercise, set number): adjustment} for rows that have one."""
    return {
        row_key: adjustment
        for row_key, _, _, adjustment in read_lift_rows(note_text)
        if adjustment
    }


def read_day_heading(note_text):
    """Return the note's "# Day" heading text, or None if it has none."""
    heading_match = DAY_HEADING_PATTERN.search(note_text)
    return heading_match.group(1).strip() if heading_match else None


def read_lift_history(today, input_dir, day_name=None, split_name=""):
    """Return (history_by_exercise, exercise_order, past_note_paths,
    template_note_path).
    template_note_path is the newest past note, or with day_name the newest one
    whose heading matches it (any case). None if there's no such note.
    exercise_order is the (exercise, set number) rows of that note, in order.
    The set number is either a set's position (older notes, one row per set) or
    the set count (one row per exercise).
    history_by_exercise maps an exercise to its real sessions (weight and reps
    logged) as (weight, reps) tuples, newest first, one per note: the first
    logged row of that exercise, from every note that has it, whatever its day.
    The note column is ignored on purpose: the plan is weight and reps only.
    past_note_paths is newest first. Reading stops once every exercise has
    enough sessions for the stall check, since older ones are never used.
    With split_name, only notes in YYYY-MM/<split_name>/ count."""
    note_glob = f"*/{split_name}/*.md" if split_name else "**/*.md"
    past_note_paths = sorted(
        (path for path in input_dir.glob(note_glob) if path.name < f"{today}.md"),
        key=lambda note_path: note_path.name,
        reverse=True,
    )
    template_note_path = next(
        (
            note_path
            for note_path in past_note_paths
            if day_name is None
            or (read_day_heading(note_path.read_text()) or "").lower()
            == day_name.lower()
        ),
        None,
    )
    if template_note_path is None:
        return {}, [], past_note_paths, None
    exercise_order = [
        row_key for row_key, _, _, _ in read_lift_rows(template_note_path.read_text())
    ]
    history_by_exercise = {}
    for note_path in past_note_paths:
        exercises_logged_in_note = set()
        for (exercise_name, _), weight, reps, _ in read_lift_rows(
            note_path.read_text()
        ):
            if exercise_name in exercises_logged_in_note:
                continue
            if weight and reps and float(weight) > 0 and int(reps) > 0:
                exercises_logged_in_note.add(exercise_name)
                history_by_exercise.setdefault(exercise_name, []).append(
                    (float(weight), int(reps))
                )
        every_exercise_has_enough_sessions = all(
            len(history_by_exercise.get(exercise_name, []))
            >= SESSIONS_WITHOUT_REP_GAIN_BEFORE_STALL_DROP
            for exercise_name, _ in exercise_order
        )
        if every_exercise_has_enough_sessions:
            break
    return history_by_exercise, exercise_order, past_note_paths, template_note_path


def read_sleep_property(note_path):
    """Return the hours in a note's sleep property, or None if it's blank or
    the note doesn't exist."""
    if not note_path.exists():
        return None
    sleep_match = SLEEP_PROPERTY_PATTERN.search(note_path.read_text())
    return float(sleep_match.group(1)) if sleep_match else None
