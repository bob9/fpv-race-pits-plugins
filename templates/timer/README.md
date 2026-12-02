# My timer

A pretend lap timer for [fpv-race-pits](https://fpv-race-pits.com): it invents a gate pass for every pilot on
track every 18–26 seconds. Use it to practise race control, or as the starting point for connecting real timing
hardware. (Replace this with the hardware or service your timer talks to.)

## What it adds

- **A timer**, "Pretend timer", in **Settings → Timers → Add timer**, up to 8 seats.

## Settings

| Setting | What it does |
| --- | --- |
| Shortest lap / Longest lap | How fast the pretend pilots fly. |

## Permissions

None. A real timer on USB asks for **serial**; one on the network for **network** (with its address in
`networkHosts`).

## Try it

In this folder, with [the registry's tools](https://github.com/bob9/fpv-race-pits-plugins) cloned next to it:

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --timer 5 --settings '{"minLapSeconds": 1, "maxLapSeconds": 2}'
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
