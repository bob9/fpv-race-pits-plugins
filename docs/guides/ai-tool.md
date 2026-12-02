# Make an AI tool

An ai-tool plugin gives AI agents connected to fpv-race-pits — Claude, ChatGPT, Gemini, any MCP client — new tools:
questions they can answer ("who's flying the most consistent laps?") or things they can do ("post the podium to
Discord"). Each tool is an action of your plugin. Example: [`bob9/fpv-race-pits-plugin-race-stats`](https://github.com/bob9/fpv-race-pits-plugin-race-stats);
template: [`templates/ai-tool`](../../templates/ai-tool).

## plugin.json

```json
{
  "id": "io.github.yourname.heat-coach",
  "name": "Heat coach",
  "version": "1.0.0",
  "type": "ai-tool",
  "description": "Lets AI agents compare a pilot's laps with the heat's best and say where time is lost.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["ai", "results"],
  "keywords": ["ai", "agent", "mcp", "coaching"],
  "entry": { "run": { "default": { "command": "node", "args": ["main.mjs"] } } },
  "capabilities": ["events"],
  "permissions": [],
  "subscribe": ["race.lap", "race.result"],
  "actions": [
    { "name": "compare", "title": "Compare a pilot",
      "paramsSchema": { "type": "object", "required": ["pilot"], "properties": {
        "pilot": { "type": "string", "title": "Pilot (name)" },
        "heats": { "type": "integer", "title": "Heats to look at", "minimum": 1, "maximum": 20, "default": 3 } } } }
  ],
  "contributes": {
    "tools": [
      { "name": "compare_pilot", "title": "Compare a pilot with the best",
        "description": "How a pilot's laps compare with the fastest in their recent heats: their best and average lap, the gap to the heat's best, and how consistent they are. Give pilot (a name; part of it works) and optionally heats (default 3). Use when someone asks how a pilot is doing or what they should work on.",
        "action": "compare", "scope": "read", "readOnly": true }
    ]
  }
}
```

The tool's input schema is the action's `paramsSchema`. Agents see it as `heat-coach__compare_pilot`.

## The code

```js
import { Plugin } from "./fpvracepits.mjs";
import { Laps } from "./lib.mjs";          // your logic, tested in test/

const p = new Plugin();
const laps = new Laps();
p.onEvent("race.lap", (ev) => laps.add(ev.data));
p.handle("action.compare", async ({ pilot, heats = 3 }) => laps.compare(pilot, heats));
p.run();
```

Return plain data the agent can read and retell — numbers with their units in the name (`bestSeconds`), a `note`
when there's nothing to say, and, when a name didn't match, the names that would.

## Tools that change things

A tool that posts, writes or changes race data needs:

- a `scope` that allows it (`broadcast` to post or show something, `results:write`, `race-control` …) — agents with
  read-only tokens can't call it;
- `"consent": true` when it's public or hard to undo: the agent must ask the race director and pass
  `userConfirmed: true`;
- `"destructive": true` if it deletes or overwrites.

Keep such tools few and obvious. A plugin's tools only exist while it runs, and the agent can only call actions the
plugin declared.

## Data beyond what you heard

- Read race data with `store.read`: `p.store("listEvents")`, `p.store("getRace", {id})`, `p.store("listResults", {id: eventId})`.
- Or, with protocol 1.2, ask for `apiScopes: ["read"]` and call any read route: `p.api("GET", "/events")`.
- Keep what you learn across restarts in KV (1.2) or files (`files`).

## Test

In your plugin's folder:

```sh
node --test test/
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --tool compare_pilot='{"pilot": "Zippy"}'
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke --run-tests
```

The smoke run calls every `readOnly` tool once with sample values for required parameters, so make them cope with
"nothing yet" and unknown names. Then try it for real: with developer mode on, ask your agent to
`load_dev_plugin` the folder and call the tool ([testing](../testing.md)).
