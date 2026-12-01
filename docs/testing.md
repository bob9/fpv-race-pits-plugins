# Testing a plugin

Three levels, fastest first. Do all three before you open a pull request.

## 1. Its own tests

Keep the logic in plain functions with no I/O (`lib.mjs`, `tally.py`) and test those:

| Language | Where | Run |
| --- | --- | --- |
| JavaScript | `test/*.test.mjs`, using `node:test` and `node:assert` | `node --test test/` |
| Python | `tests/test_*.py`, using `unittest` | `python3 -m unittest discover -s tests` |
| Go | `*_test.go` | `go test ./...` |

CI runs them on every pull request (`validate.py --run-tests`). The templates all have examples.

## 2. In the stand-in app, without fpv-race-pits

```sh
python3 scripts/devhost.py plugins/my-plugin --race                 # play a heat
python3 scripts/devhost.py plugins/my-plugin --action snapshot      # press a button
python3 scripts/devhost.py plugins/my-plugin --tool my_tool='{"pilot": "Zippy"}'
python3 scripts/validate.py plugins/my-plugin --smoke --run-tests --package   # what CI will say
```

`devhost.py` behaves like the app (the protocol, the permission checks, the environment) and prints every message,
so most problems show up here in seconds. It has sample race data for `store.*`, keeps KV in memory, and only goes
online with `--allow-network`. Everything it can do: [tools](reference/tools.md#devhostpy--the-stand-in-app).

## 3. In fpv-race-pits (developer mode)

1. **Settings → Plugins → Developer mode** — turn it on (only the race director can).
2. **Load a folder** — the full path of your plugin's folder. It runs in place, marked **Your development copy**, with
   the permissions its plugin.json asks for.
3. Change files, press **Reload**. **Logs** shows what it printed, its log lines, and anything the app refused
   ("permission denied: net.fetch to api.example.org isn't in networkHosts").
4. **Settings** draws its settings form; its **actions** are buttons; its panels, pages, scenes, skins and screens
   appear where they belong.

Race with the simulator timer to send it real laps. Turn developer mode off when you're done: development copies
stop until it's on again.

### With an AI agent

An agent connected to fpv-race-pits over MCP (Claude Desktop, Claude Code, ChatGPT, Gemini …, with a token that has
the `plugins` scope) can drive the same loop once developer mode is on:

| Tool | Does |
| --- | --- |
| `scaffold_plugin` `{name, description, id}` | makes a Node.js plugin from the app's template in its `plugin-dev` folder, and loads it |
| `load_dev_plugin` `{path}` | loads a folder in place (agents may load folders inside `plugin-dev`; any other folder the race director loads) |
| `reload_plugin` `{pluginId}` | re-reads the folder and restarts it |
| `plugin_logs` `{pluginId}` | its recent log lines — read these first when something's wrong |
| `run_plugin_action` `{pluginId, action, params}` | press a button |
| `configure_plugin` `{pluginId, values}` | change settings (secrets can be set, never read) |
| `get_plugin`, `list_plugins`, `set_plugin_enabled` | look and switch |
| `<plugin>__<tool>` | your plugin's AI tools, while it runs |

To test a plugin from this repository through an agent on the race computer: `scaffold_plugin` with the same id,
copy your files over the scaffolded folder, `reload_plugin`, then `plugin_logs` and `run_plugin_action`. (Or ask the
race director to **Load a folder** with your checkout.) See [build with AI](build-with-ai.md).

## Before the pull request

- [ ] `python3 scripts/validate.py plugins/<name> --smoke --run-tests --package` passes, warnings read
- [ ] It ran in the app: installed, turned on, did its job, turned off cleanly
- [ ] Its logs are quiet and useful — no secrets, no noise every lap
- [ ] Offline (unplug the network): it doesn't crash, and says what it couldn't do
- [ ] The README says what it does, its settings, and why it needs each permission
- [ ] Screenshots show it at work
