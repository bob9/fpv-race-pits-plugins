# My AI tool

Gives AI agents connected to [fpv-race-pits](https://fpv-race-pits.com) a tool that answers "how did the last heat
go?" (replace this with what your tools do). A template for an `ai-tool` plugin.

## What it adds

- **A tool for AI agents**, `last_heat_summary`: each pilot's position, laps, best lap and personal bests in the
  most recent heat, optionally for one pilot. It only reads, so agents with the **read** scope can use it.
- **A button**, "Last heat summary", that shows the same.

Ask your agent: *"Who won the last heat, and did anyone set a PB?"*

## Permissions

None: it only listens to laps and results.

## Try it

In this folder, with [the registry's tools](https://github.com/bob9/fpv-race-pits-plugins) cloned next to it:

```sh
node --test test/
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --tool last_heat_summary
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --tool last_heat_summary='{"pilot": "Zippy"}'
```

In the app, with developer mode on, an agent can load it (`load_dev_plugin`) and call
`ai-tool-template__last_heat_summary`.

## Changes

See [CHANGELOG.md](CHANGELOG.md).
