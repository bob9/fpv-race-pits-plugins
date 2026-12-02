# My voice

A caller voice for [fpv-race-pits](https://fpv-race-pits.com). This template speaks in beeps — one per word — so it
runs on any computer; replace `synth.py` with your text-to-speech engine or service. (Then say here which voices
and languages it has.)

## What it adds

- **Caller voices**: "Beep" (English), in **Settings → Sound & voice**.

## Settings

| Setting | What it does |
| --- | --- |
| Beep pitch | How high the beeps are. |

## Permissions

None. A cloud voice asks for **network**, with its service's address in `networkHosts`, and keeps its API key in a
setting with `"format": "password"`.

## Try it

In this folder, with [the registry's tools](https://github.com/bob9/fpv-race-pits-plugins) cloned next to it:

```sh
python3 -m unittest discover -s tests
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --speak "Pilots, arm your quads"
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
