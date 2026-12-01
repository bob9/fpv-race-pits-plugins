# Lap ticker

A live feed of every lap in the heat, newest first, with personal bests and the fastest lap of the event picked
out. It is also the example of a plugin that adds its own **panel**: a page that runs, sandboxed, inside
fpv-race-pits and talks to its plugin over `postMessage`.

![The ticker](screenshots/ticker.png)

## What it adds

- **A panel**, "Lap ticker", for the operator screen (put it on the big screen or the stream too).
- **Buttons**: "Current ticker" and "Clear the ticker".

## Settings

| Setting | What it does |
| --- | --- |
| Panel title | The heading of the panel. |
| Laps to show | 3–30; older laps scroll off. |
| Show lap times | Lap times, or positions. |
| Highlight | Personal bests, event bests only, or nothing. |

## Permissions

None. It only listens to laps (`race.lap`) and the race state (`race.state`).

## How it works

- [`main.mjs`](main.mjs) keeps the latest laps and publishes them on `plugin.dev.fpvracepits.lap-ticker.ticker`.
- [`ui/index.html`](ui/index.html) is the panel: it asks for a `snapshot` when it opens and redraws on every
  ticker message. It picks up the club's colours from the theme the app sends.

```sh
python3 scripts/devhost.py plugins/lap-ticker --race --action snapshot
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
