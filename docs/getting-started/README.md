# Getting started

You'll make a plugin, run it without the app, check it the way the registry does, try it in fpv-race-pits, and
(if you like) publish it. About five minutes for the first run.

## What you need

- **This repository**: fork it on GitHub, then `git clone` your fork (or just clone it to try things).
- **Python 3.9+**: the tools are Python with no extra packages.
- For a plugin with code: **Node.js 18+** (JavaScript), **Python 3.9+**, or **Go 1.24+**. A theme or scene pack
  needs nothing else.
- To try it in the app: **fpv-race-pits** on the same computer.

## Pick a path

| Path | Time | You'll make |
| --- | --- | --- |
| [A theme, no code](first-theme.md) | 5 min | a new look for every screen |
| [JavaScript](first-plugin-js.md) | 5 min | a plugin that reacts to laps and has a button |
| [Python](first-plugin-python.md) | 5 min | the same, in Python |
| [Go](first-plugin-go.md) | 10 min | a compiled plugin (good for timers and hardware) |

Not sure which **type** of plugin you're making? [Plugin types](../concepts/plugin-types.md) has the list, what each
needs and what the app does with it.

## The loop

Every path follows the same five steps:

```sh
# 1. Start from the template for your type (it fills in your id and name, and adds you to CODEOWNERS)
python3 scripts/new-plugin.py --type overlay --id com.yourclub.lap-board --name "Lap board" --github your-github-name

# 2. Run it without the app: a pretend heat, its buttons, its AI tools
python3 scripts/devhost.py plugins/lap-board --race --action current

# 3. Check it the way the registry will
python3 scripts/validate.py plugins/lap-board --smoke --run-tests

# 4. Try it in the app: Settings → Plugins → Developer mode → Load a folder → plugins/lap-board

# 5. Publish: commit, push to your fork, open a pull request (docs/publishing.md)
```

**Ids.** A plugin's id is lowercase reverse-DNS of something you own — `com.yourclub.lap-board`, or
`io.github.yourname.lap-board` if you have no domain. It never changes once published. `dev.fpvracepits.*` is
reserved for the fpv-race-pits team.

**Using an AI agent?** Point it at [AGENTS.md](../../AGENTS.md), or read [Build with AI](../build-with-ai.md).
