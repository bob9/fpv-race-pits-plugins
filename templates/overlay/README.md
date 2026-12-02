# My overlay

An overlay for [fpv-race-pits](https://fpv-race-pits.com): the heat's last lap — pilot, lap and time, with personal
bests picked out — as a panel on the stream, and as data your custom screens can use. (Replace this with what your
overlay shows.)

![The panel](screenshots/panel.png)

## What it adds

- **A panel**, "Last lap", for the stream and the big screen (see-through background, the club's colours).
- **A data feed**, `last-lap`, that custom screens can bind to.
- **A button**, "What it shows now".

## Settings

| Setting | What it does |
| --- | --- |
| Heading | The words above the lap (default "Last lap"). |
| Show the pilot's position | P1, P2 … next to the name. |

## Permissions

None. It only listens to laps and race state, and shows them.

## Try it

In this folder, with [the registry's tools](https://github.com/bob9/fpv-race-pits-plugins) cloned next to it:

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action current   # a simulated heat, no app needed
node --test test/                                                                 # its tests
```

In the app: **Settings → Plugins → Developer mode → Load a folder**, then open the panel.

## Changes

See [CHANGELOG.md](CHANGELOG.md).
