# LiftCLI

`src/plan_lift.py` plans today's lift from your past sessions and last night's sleep.
It writes today's note and prints a table of what changed.

## Run

```
python3 liftcli.py [--day NAME] [--sleep HOURS] [--input-dir DIR] [--output-dir DIR]
```

| Arg | What it does |
| --- | --- |
| `--day` | Plan from the newest note with this `# heading`, e.g. `--day Lower`. Default: the newest note. |
| `--sleep` | Hours slept last night. Skips Google Health and the `sleep:` property. |
| `--split` | Split folder to plan, e.g. `--split "PPL 2x"`. Skips the split question. |
| `--input-dir` | Folder of past sessions, as `YYYY-MM/<split>/YYYY-MM-DD.md`. Default: `LIFTING_DIR` in `.env`. Without either, the script asks. |
| `--output-dir` | Folder for today's note. It goes in `YYYY-MM/<split>/` inside it. Default: the input folder. |

Run it from the repo folder. It clears the screen, prints the LiftCLI banner, and asks for the date to plan
(Enter for today; other dates skip Google Health sleep). Next it asks which split to plan
(Enter for `LIFTING_SPLIT` from `.env`). Then it asks for your lifting folder
(Enter for `LIFTING_DIR`). Give the whole folder: the script finds the month
and split folders inside it. If that date's note already has a plan, it warns
and asks before overwriting it.

Keep each split in its own folder inside the month, e.g.
`2026-11/PPL 2x/2026-11-30.md`. Each split is planned from its own notes only.
Notes outside a split folder are ignored.

Try it on the sample notes:

```
python3 liftcli.py --input-dir examples/notes --output-dir /tmp/lift-demo
```

## Your config

Your settings live in two gitignored files. Each has a committed example to copy.

| File | Holds | Start from |
| --- | --- | --- |
| `config.toml` | Lift names, rep targets, weight steps, sleep cutoffs | `config.example.toml` |
| `.env` | Google Health credentials, `LIFTING_DIR` | `.env.example` |

1. Copy `config.example.toml` to `config.toml` and edit it. Every setting has a
   comment. Lift names must match your notes. Without `config.toml`, the
   script uses the example.
2. Optional: copy `.env.example` to `.env`. Set `LIFTING_DIR` to your notes
   folder. For sleep from Google Health, fill in your OAuth client ID and secret.
   The script reuses the refresh token that the google-health MCP saved at
   `GOOGLE_HEALTH_TOKEN_PATH`. Git ignores `.env`.

Python 3.11 or newer. No packages to install.

## Sleep

The script finds last night's sleep in this order:

1. The `--sleep` flag, if given.
2. The Google Health API, if `.env` works and sleep has synced.
3. The `sleep:` property in today's note, in hours (for example `sleep: 6.5`).
   No Fitbit? Create today's note with just that property, then run the script.
4. None of these? The script skips the sleep rules and plans from weight and reps.

It writes the hours it used into the `sleep:` property of today's note.

## Notes

Each note is a markdown table with the columns Exercise, Set, Weight, Reps,
RIR, Adj., and Notes. Properties are `start:`, `end:`, and `sleep:`. The `# heading` names the
day (`# Fullbody`, `# Upper`, `# Push`).

All notes go in one folder, one subfolder per month:

```
lifting/
  2026-09/
    2026-09-29.md
  2026-10/
    2026-10-01.md
    2026-10-03.md
```

Other layouts, like one folder per split day, aren't read.

- **Exercise order** comes from your newest note, or with `--day` the newest
  note with that heading. To add, drop, or reorder a lift, edit that note.
  There is no split list.
- **Sets**: the rules run on each lift's first set. Later sets copy its
  weight and aim (straight sets), and the chat table shows one row per lift.
- **Splits** work by heading. Run `--day Lower` on lower days. A lift's
  history comes only from notes that have it, so an Upper lift's stall check
  skips the Lower days in between.
- **RIR and Notes** are yours. The script reads only weight, reps, and Adj.,
  leaves RIR blank, and writes `aim N` in Notes.
- **Adj.** holds machine settings like seat height. It carries over from the
  note you plan from. Older notes with a setting after the name, like
  `Incline press (7)`, get it moved into Adj.
- **A new exercise** with no logged weight shows `?` and the rule "no history".
  Pick a starting weight yourself.

## Rules

`plan_exercise` in `src/transform/plan.py` calls the rules top to bottom. The first
one that returns a plan wins.

| Rule | Fires when | Does |
| --- | --- | --- |
| short sleep | Sleep under the cutoff | Holds last weight and reps |
| too few reps | Reps at or below half the go-up reps | Drops 5% |
| stall | 5 sessions at one weight with no rep gain | Drops 5% |
| step up | Reps hit the go-up reps | Adds one step: 5 lb for `compound_lifts`, else 2.5 |
| +1 rep | Anything else | Aims for one more rep |

Short sleep also skips accessories, in `drop_order`. All the numbers live in
`config.toml`. Each rule's source is in `docs/references.bib`, cited by key in its
docstring.

## Layout

| Path | Job |
| --- | --- |
| `src/extract/` | Reads sleep (`google_health.py`) and past notes (`lift_notes.py`). |
| `src/transform/` | The rules (`rules.py`) and the plan (`plan.py`). |
| `src/write/` | Writes today's note and prints the table. |
| `src/settings.py` | Loads `config.toml` and `.env`. Don't edit it. |
| `examples/notes/` | Made-up notes for trying the script. |
| `test/` | Rule, note-reading, and end-to-end tests. Run `python3 -m unittest`. They always use `config.example.toml`. |
| `test_files/` | Notes for each split (fullbody, upper/lower, push/pull/legs) that the end-to-end tests plan from. |
