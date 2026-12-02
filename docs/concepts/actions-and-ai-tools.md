# Actions and AI tools

An **action** is something a plugin does when asked. One handler serves all of these at once:

- a **button** in Settings → Plugins → the plugin (and in its pages and slots),
- the REST call `POST /api/v1/plugins/<id>/actions/<name>` (an API token with the `plugins` scope),
- an **AI tool**, when `contributes.tools` points at it.

## Actions

```json
"actions": [
  { "name": "post-podium", "title": "Post a podium now", "description": "Posts the podium of a race (default: the last confirmed one).",
    "paramsSchema": { "type": "object", "properties": { "raceId": { "type": "string", "title": "Race id (optional)" } } } }
]
```

```js
p.handle("action.post-podium", async ({ raceId } = {}) => {
  // …
  return { posted: true };          // any JSON: shown to the person, returned to the API or the agent
});
```

Names are 1–64 characters: a lowercase letter, then letters, digits and `-`. `paramsSchema` uses the same JSON Schema
subset as [settings](settings.md): the app draws a form for it and checks what's sent. Throw an error to fail —
the message is shown, so write it for a race director ("add the API key in the plugin's settings first"). From 1.2,
params also carry `_caller: {lang, role, origin, port}`: answer in `lang` when you can. An action marked
`"hidden": true` (1.2) is for the plugin's own pages only.

## AI tools

fpv-race-pits has an MCP server: Claude, ChatGPT, Gemini and other agents connect to it with an API token and call
its tools. `contributes.tools` turns actions into tools:

```json
"contributes": {
  "tools": [
    { "name": "fastest_laps", "title": "Fastest laps today",
      "description": "The fastest laps flown today, quickest first, with the pilot and seconds. Give limit (default 5) and optionally pilot (a name). Use for \"what's the fastest lap today?\".",
      "action": "fastest-laps", "scope": "read", "readOnly": true }
  ]
}
```

| Field | Meaning |
| --- | --- |
| `name` | the tool's name: lowercase, digits and `_`, up to 48 characters. Agents see `<plugin>__<name>`, where `<plugin>` is the last part of your id (`race-stats__fastest_laps`). |
| `description` | **the most important line you'll write**: agents pick tools by it. Say what it returns, what to pass, and when to use it. |
| `action` | the action it runs; its `paramsSchema` becomes the tool's input schema |
| `scope` | the API-token scope an agent needs: `read` for tools that only read; `broadcast`, `results:write`, `race-control` … for ones that change things. Defaults to `read` for `readOnly` tools, else `plugins`. |
| `readOnly` | it changes nothing (agents may call it freely) |
| `destructive` | it deletes or overwrites something |
| `consent` | the agent must ask the race director first (and pass `userConfirmed: true`). Use it for anything that posts publicly, changes results or affects a live race. |

Tools appear while the plugin runs and vanish when it's off. Test them without the app, in your plugin's folder:

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --tool fastest_laps='{"limit": 3}'
```

## Good tools

- **Return data, not prose**: `{ "laps": [{ "pilot": "Zippy", "seconds": 20.98 }] }` — the agent writes the sentence.
  Name units (`seconds`, `Ms`).
- **Say why it's empty**: `{ "laps": [], "note": "No laps from Bob today." }` — and, when a name didn't match, what
  would (`"known": ["Zippy", "Blade"]`).
- **Accept what people say**: pilot names (part of a name), not only ids.
- **Few, focused tools** beat one tool with a dozen modes. Three is plenty for most plugins.
- **Read-only first.** A tool that changes something needs a scope that allows it and, usually, `consent`.
