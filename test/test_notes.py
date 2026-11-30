"""Tests reading the notes in test_files: which note --day picks, and that a
lift's history only comes from notes that have that lift.

test_files is one notes folder laid out as YYYY-MM/<split>/YYYY-MM-DD.md.
Each split has 3 rounds of notes across 2026-09 and 2026-10.
In every day the first lift stalls (same weight and reps), the second gains
up to 8 reps, and the third gains a rep each session (4, 5, 6).
Fullbody also has Ab Crunch (goes up at 12 reps): 9, 11, 13."""

import tempfile
import unittest
from pathlib import Path

from src.extract.lift_notes import (
    read_adjustments,
    read_lift_history,
    read_lift_rows,
)

TEST_FILES_DIR = Path(__file__).resolve().parent.parent / "test_files"
TODAY = "2026-11-01"


class TestFullbodyNotes(unittest.TestCase):
    def setUp(self):
        self.split_name = "fullbody"

    def test_no_day_picks_the_newest_note(self):
        _, exercise_order, past_note_paths, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name
        )
        self.assertEqual(len(past_note_paths), 3)
        self.assertEqual(template_note_path.name, "2026-10-02.md")
        self.assertEqual(
            exercise_order,
            [
                ("Bench Press", 1),
                ("Leg Press", 1),
                ("Bicep Curl", 1),
                ("Ab Crunch", 1),
            ],
        )

    def test_history_is_newest_first(self):
        history_by_exercise, _, _, _ = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name
        )
        self.assertEqual(history_by_exercise["Bench Press"], [(135, 6)] * 3)
        self.assertEqual(
            history_by_exercise["Leg Press"], [(270, 8), (270, 7), (270, 6)]
        )
        self.assertEqual(history_by_exercise["Bicep Curl"], [(30, 6), (30, 5), (30, 4)])
        self.assertEqual(
            history_by_exercise["Ab Crunch"], [(70, 13), (70, 11), (70, 9)]
        )


class TestUpperLowerNotes(unittest.TestCase):
    def setUp(self):
        self.split_name = "upper_lower"

    def test_no_day_picks_the_newest_note(self):
        _, _, _, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name
        )
        self.assertEqual(template_note_path.name, "2026-10-03.md")

    def test_upper_picks_the_newest_upper_note(self):
        _, exercise_order, _, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "Upper"
        )
        self.assertEqual(template_note_path.name, "2026-10-02.md")
        self.assertEqual(
            exercise_order,
            [("Bench Press", 1), ("Seated Row", 1), ("Bicep Curl", 1)],
        )

    def test_day_name_ignores_case(self):
        _, _, _, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "upper"
        )
        self.assertEqual(template_note_path.name, "2026-10-02.md")

    def test_upper_history_skips_lower_days(self):
        """3 Upper sessions with a Lower day between each."""
        history_by_exercise, _, _, _ = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "Upper"
        )
        self.assertEqual(history_by_exercise["Bench Press"], [(135, 6)] * 3)
        self.assertEqual(
            history_by_exercise["Seated Row"], [(110, 8), (110, 7), (110, 6)]
        )

    def test_lower_history_skips_upper_days(self):
        history_by_exercise, _, _, _ = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "Lower"
        )
        self.assertEqual(history_by_exercise["Leg Press"], [(270, 6)] * 3)
        self.assertEqual(
            history_by_exercise["Calf Raise"], [(140, 6), (140, 5), (140, 4)]
        )


class TestPushPullLegsNotes(unittest.TestCase):
    def setUp(self):
        self.split_name = "push_pull_legs"

    def test_no_day_picks_the_newest_note(self):
        _, _, _, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name
        )
        self.assertEqual(template_note_path.name, "2026-10-04.md")

    def test_push_picks_the_newest_push_note(self):
        _, _, _, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "Push"
        )
        self.assertEqual(template_note_path.name, "2026-10-02.md")

    def test_pull_picks_the_newest_pull_note(self):
        _, _, _, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "Pull"
        )
        self.assertEqual(template_note_path.name, "2026-10-03.md")

    def test_seated_row_history_only_from_pull_days(self):
        """Seated Row is only on Pull, so Push and Legs days don't count."""
        history_by_exercise, _, _, _ = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "Pull"
        )
        self.assertEqual(
            history_by_exercise["Seated Row"], [(110, 8), (110, 7), (110, 6)]
        )

    def test_bench_history_only_from_push_days(self):
        history_by_exercise, _, _, _ = read_lift_history(
            TODAY, TEST_FILES_DIR, self.split_name, "Push"
        )
        self.assertEqual(history_by_exercise["Bench Press"], [(135, 6)] * 3)


class TestEdgeCases(unittest.TestCase):
    def test_unknown_day_finds_no_note(self):
        _, exercise_order, _, template_note_path = read_lift_history(
            TODAY, TEST_FILES_DIR, "upper_lower", "Push"
        )
        self.assertIsNone(template_note_path)
        self.assertEqual(exercise_order, [])

    def test_empty_folder_has_no_notes(self):
        with tempfile.TemporaryDirectory() as empty_dir:
            _, _, past_note_paths, template_note_path = read_lift_history(
                TODAY, Path(empty_dir), "fullbody"
            )
        self.assertEqual(past_note_paths, [])
        self.assertIsNone(template_note_path)

    def test_today_and_later_notes_are_not_history(self):
        """On 2026-10-02 only the two fullbody notes before it count."""
        _, _, past_note_paths, template_note_path = read_lift_history(
            "2026-10-02", TEST_FILES_DIR, "fullbody"
        )
        self.assertEqual(
            [note_path.name for note_path in past_note_paths],
            ["2026-09-30.md", "2026-09-28.md"],
        )
        self.assertEqual(template_note_path.name, "2026-09-30.md")

    def test_skipped_and_blank_rows_are_not_sessions(self):
        """A skipped row (weight 0) and an unlogged row (no reps) are ignored,
        but the lift is still planned."""
        with tempfile.TemporaryDirectory() as temporary_dir:
            month_dir = Path(temporary_dir) / "2026-10" / "fullbody"
            month_dir.mkdir(parents=True)
            (month_dir / "2026-10-01.md").write_text(
                "| Calf Raise | 1 | 140 | 6 | 1 |\n| Leg Curl | 1 | 90 | 6 | 1 |\n"
            )
            (month_dir / "2026-10-03.md").write_text(
                "| Calf Raise | 1 | 0 | | skipped |\n"
                "| Leg Curl | 1 | 92.5 | | aim 7 |\n"
            )
            history_by_exercise, exercise_order, _, _ = read_lift_history(
                TODAY, Path(temporary_dir), "fullbody"
            )
        self.assertEqual(exercise_order, [("Calf Raise", 1), ("Leg Curl", 1)])
        self.assertEqual(history_by_exercise["Calf Raise"], [(140, 6)])
        self.assertEqual(history_by_exercise["Leg Curl"], [(90, 6)])

    def test_adjustment_comes_from_column_or_name_suffix(self):
        """The Adj. column wins; an older "(7)" after the name moves to Adj."""
        note_text = (
            "| Incline press Yellow (7) | 1 | 170 | 9 | |\n"
            "| Pec Deck | 1 | 220 | 4 | 1 | seat 3 | aim 6 |\n"
            "| Leg Curl | 1 | 205 | 6 | 1 | | aim 7 |\n"
        )
        self.assertEqual(
            read_adjustments(note_text),
            {("Incline press Yellow", 1): "7", ("Pec Deck", 1): "seat 3"},
        )

    def test_letters_stuck_to_numbers_are_skipped(self):
        """A typo like "a87.5" still reads as 87.5, and "6x" as 6 reps."""
        self.assertEqual(
            read_lift_rows("| Forearm cable curl | 1 | a87.5 | 6x | |\n"),
            [(("Forearm cable curl", 1), "87.5", "6", "")],
        )


if __name__ == "__main__":
    unittest.main()
