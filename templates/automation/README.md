# My automation

Keeps a running tally of laps flown and heats won per pilot for the day, and announces milestones ("Zippy just
flew lap 50 today!"). A template for an [fpv-race-pits](https://fpv-race-pits.com) automation plugin: something
that happens by itself when racing does. (Replace this with what yours does.)

## What it adds

- **Buttons**: "Today's tally" and "Start a new day".
- A notification at every milestone.

## Settings

| Setting | What it does |
| --- | --- |
| Announce every … laps | 50 by default; 0 turns the announcements off. |

## Permissions, and why

| Permission | Why |
| --- | --- |
| Keep files in its own folder | saves the tally, so a restart doesn't lose it |
| Show notifications | announces milestones |

## Try it

```sh
cd templates/automation && python3 -m unittest discover -s tests && cd -
python3 scripts/devhost.py templates/automation --race --action tally
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
