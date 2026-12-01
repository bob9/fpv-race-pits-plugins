# Race log (CSV)

Writes every lap to a CSV file — one row per lap, ready for Excel, Numbers or Google Sheets — in the plugin's own
data folder. It is also the example of a plugin in **Python** that does something by itself as racing happens
(an *automation*).

## What it adds

- A CSV file, `laps.csv` (the name is a setting), with: time, race, pilot, pilot id, lap, lap seconds, position and
  whether it was a personal best.
- **A button**, "File summary": where the file is and how many laps it holds.

## Settings

| Setting | What it does |
| --- | --- |
| File name | Saved in the plugin's data folder (letters, digits, `.`, `_`, `-`, ending in `.csv`). |
| Separator | Comma, semicolon (for spreadsheets that use a decimal comma) or tab. |
| Include holeshots | Also log the pass that starts lap 1. |

## Permissions, and why

| Permission | Why |
| --- | --- |
| Keep files in its own folder | the CSV file lives there |

## Try it

```sh
python3 scripts/devhost.py plugins/race-log --race --action summary
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
