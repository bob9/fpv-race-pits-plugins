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

```sh
cd templates/voice && python3 -m unittest discover -s tests && cd -
python3 scripts/devhost.py templates/voice --speak "Pilots, arm your quads"
```

## Changes

See [CHANGELOG.md](CHANGELOG.md).
