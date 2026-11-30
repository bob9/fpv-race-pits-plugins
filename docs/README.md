# Writing fpv-race-pits plugins

A plugin adds something to fpv-race-pits: a timer, a race format, a voice, a video processor, a page, stream
scenes for OBS, a data feed for custom screens, tools for AI agents, an inbound webhook, or a sync with
another event system. This guide is for plugin authors. The wire-level reference is
[PROTOCOL.md](PROTOCOL.md); the manifest's JSON Schema is [plugin.schema.json](plugin.schema.json).

## How plugins run

- **Out of process.** A plugin is its own program (Node.js, Python, Go, anything) that fpv-race-pits starts and
  talks to with JSON-RPC 2.0 over stdin/stdout, one message per line (`transport: "stdio"`), or a program
  elsewhere on the network that connects to `ws://<fpv-race-pits>/api/plugin/ws` with its token
  (`transport: "websocket"`). If it crashes, race control carries on; fpv-race-pits restarts it with back-off.
- **Built in.** First-party plugins compiled into fpv-race-pits (the **AUFPV platform** is one) speak exactly the
  same protocol over an in-process pipe (`transport: "builtin"`, never allowed in a `plugin.json`). They show
  up in Settings → Plugins like any other plugin, can be turned off, and use the same extension points. An
  **optional** built-in, such as AUFPV, isn't installed on a new computer: the plugin registry offers it, it installs
  offline from the app itself, and it can be removed again.

## Quick start (Node.js)

1. In fpv-race-pits: **Settings → Plugins → Developer mode** → turn it on.
2. **New plugin from the template**: give it a name. fpv-race-pits writes a folder (`<data>/plugin-dev/<name>/`)
   with `plugin.json`, `main.mjs`, `fpvracepits.mjs` (the SDK), `ui/index.html` and a README, and loads it.
3. Edit `main.mjs` / `plugin.json`, then press **Reload** on the plugin. Its **Logs** show what it printed,
   its own log lines and anything fpv-race-pits refused.
4. To share it, zip the folder (with `plugin.json` at the root or inside one top folder) and install the
   zip, a link to it, or the GitHub repository from **Install from file** on another computer.

An AI agent connected over MCP can do all of this for you (see "Agents" below).

A complete example is [`sdk/js/examples/discord-podium`](../sdk/js/examples/discord-podium): it posts
the podium of every confirmed race to a Discord channel.

```js
import { Plugin } from "./fpvracepits.mjs";
const p = new Plugin();

p.onEvent("race.result", async (ev) => {           // listed in plugin.json "subscribe"
  if (!ev.data?.confirmed) return;
  const winner = ev.data.results.find((r) => r.position === 1);
  await p.publishFeed("last-winner", { pilot: winner?.pilot?.name });
  await p.notifyUser(`${winner?.pilot?.name} wins!`, { level: "success" });
});

p.handle("action.hello", async ({ who }) => ({ said: `hello ${who}` }));  // a button, REST and an agent tool
p.run();
```

SDKs: `sdk/js/fpvracepits.mjs` (Node 18+, no dependencies), `sdk/python/fpvracepits.py` (Python 3.9+),
`sdk/go` (package `fpvracepits`). Each wraps the handshake, events, actions, settings, logging and the 1.1 calls
(`notifyUser`/`notify_user`/`NotifyUser`, `publishFeed`, `fetch`).

## The manifest (`plugin.json`)

```json
{
  "manifestVersion": 1,
  "id": "com.example.discord-podium",
  "name": "Discord podium",
  "version": "1.0.0",
  "protocol": "1.1",
  "entry": { "run": { "default": { "command": "node", "args": ["main.mjs"] } } },
  "capabilities": ["events"],
  "permissions": ["network", "notifications", "store.read"],
  "networkHosts": ["discord.com"],
  "subscribe": ["race.result"],
  "settings": { "type": "object", "properties": {
    "webhookUrl": { "type": "string", "format": "password", "title": "Discord webhook address" } } },
  "actions": [{ "name": "post-podium", "title": "Post a podium now" }],
  "contributes": {
    "tools": [{ "name": "post_podium", "description": "Post the podium to Discord.", "action": "post-podium", "scope": "broadcast", "consent": true }]
  }
}
```

| Field | What it is |
| --- | --- |
| `id` | Lowercase reverse-DNS, unique. |
| `version`, `minHostVersion` | Semver. Upgrades keep settings and granted permissions. |
| `protocol` | `"1"`/`"1.0"` or `"1.1"` (this guide). The host speaks 1.1; majors must match. |
| `entry.run` | Command per platform: `"<os>-<arch>"`, `"<os>"` or `"default"`. `${pluginDir}`, `${dataDir}` expand. |
| `capabilities` | What it provides: `events`, `ui`, `timer`, `race-format`, `points`, `voice`, `ai`, `audio`, `video-source`, `video-processor`, `platform`, `hardware`, **`event-sync`**, **`scene-source`**. |
| `permissions` | What it may do (below). Shown at install; enforced by the host. |
| `networkHosts` | Hosts `net.fetch` may reach (`discord.com`, `*.example.org`, `192.168.1.20:5000`). |
| `subscribe` / `publish` | Bus topics delivered to it / it may publish outside `plugin.<id>.*`. |
| `settings` | JSON Schema subset; fpv-race-pits draws the form. `format: "password"` or `writeOnly: true` = a secret. |
| `actions` | Operations: buttons in its page, `POST /api/v1/plugins/{id}/actions/{name}`, agent tools. |
| `ui` | `static` folder served (sandboxed) and `panels` (operator, stage, overlay, setup, widget). |
| `contributes` | Extension points (below). |

## Permissions

| Permission | Lets the plugin | Enforced |
| --- | --- | --- |
| `store.read` | read events, pilots, races, rounds and results (`store.*`) | every `store.*` call |
| `store.write` | change race data (reserved; no write calls yet) | — |
| `notifications` | show toasts (`ui.notify`, max 10 a minute) | `ui.notify` |
| `network` | make HTTP calls through fpv-race-pits to `networkHosts` (`net.fetch`) | allow-list, private-address guard, redirects re-checked |
| `sync.write` | import events, pilots, classes, rounds and heats as an event-sync provider | `sync.apply`, `sync.applyChanges` |
| `files`, `serial`, `video`, `audio` | its data folder, serial ports, video frames, sound | video frames; the others are declarations |

What the host can and can't enforce: calls through the protocol are checked. An out-of-process plugin is
still a program on the computer — fpv-race-pits can't stop it opening its own sockets or files, which is why the
user approves every plugin and its permissions, and why installs from links are marked **Not checked**.
Use `net.fetch` rather than your own HTTP client: it is what the user approved and it never reaches the
field network or the laptop itself unless you list that address exactly.

Permissions are granted when the user turns the plugin on. A new version that asks for more waits
("needs approval") until the user allows it again.

## Extension points (`contributes`)

### Settings

A schema-driven form in **Settings → Plugins → Settings**. Secrets (`format: "password"` or
`writeOnly: true`) are write-only: the API returns `••••••••`, sending that back keeps the stored value.
The plugin gets the real values in `initialize` and `settings.changed`.

### Pages

```json
"contributes": { "pages": [
  { "id": "home", "title": "Podium poster", "section": "tools", "path": "index.html" },
  { "id": "quick", "title": "Post now", "action": "post-podium", "form": { "type": "object", "properties": { "raceId": { "type": "string" } } } }
] }
```

A `path` page is a file in `ui.static`, shown in a **sandboxed iframe**: an opaque origin with no access to
the app's cookies, storage or API (the host also serves it with `Content-Security-Policy: sandbox`). It
talks to fpv-race-pits with `postMessage` (see PROTOCOL.md "Panel bridge"): it may run *its own plugin's*
actions and hears its own `plugin.<id>.*` events and the theme. No plugin script ever runs in the fpv-race-pits
origin. An `action` page is a form fpv-race-pits draws from `form` that runs the action.

### Stream scenes (`scene-source`)

```json
"capabilities": ["scene-source"],
"contributes": {
  "sceneSources": [
    { "id": "board", "name": "Leaderboard", "url": "{site}/overlay/leaderboard?event={remoteEvent}",
      "width": 600, "height": 900, "transparent": true, "slots": ["leaderboard"] }
  ],
  "sceneProfiles": [
    { "id": "finals", "name": "Finals look", "appliesTo": { "raceTypes": ["finals"] },
      "slots": { "leaderboard": "board", "podium": "podium" } }
  ]
}
```

URL placeholders: `{eventId}` `{raceId}` `{roundId}` `{classId}` `{clubId}` `{heat}` `{baseUrl}` (this
fpv-race-pits server) and any variables the plugin returns from `scenes.variables` (e.g. the AUFPV plugin answers
`aufpvSite` and `aufpvEventId`). A placeholder at the very start supplies the site and must be an http(s)
address; a query parameter whose placeholder has no value is dropped; any other empty placeholder makes the
scene "not ready". Slots: `starting-soon`, `up-next`, `lineup`, `race`, `results`, `leaderboard`,
`qualifying`, `bracket`, `podium`, `break`, `ending`. Race types: `practice`, `qualifying`, `time-trials`,
`finals`, `any`. `GET /api/v1/plugin-scene-sources?eventId=…` returns everything resolved (shape below).

### Data feeds

Declare `{"id":"last-winner","name":"Last winner"}` in `contributes.feeds`, then `feeds.publish`
`{feed, data}`. The latest value is at `GET /api/v1/plugin-feeds` and on the realtime topic `plugins.feed`,
so custom screens can show it.

### Agent tools

Each `contributes.tools` entry becomes an MCP tool named `<plugin>__<name>` (the plugin part is the last
segment of the id, widened if two plugins clash) that runs an action. `scope` is the API-token scope an
agent needs (default `read` for `readOnly` tools, else `plugins`); `consent: true` makes the agent ask the
race director first. Tools appear while the plugin runs and vanish when it's turned off.

### Bus events and actions

`subscribe` topics arrive as `event` notifications. A plugin may always publish to `plugin.<id>.*` (mirrored
on `plugin.event`), and to other topics it lists in `publish` (not the host's namespaces). Outbound webhooks
are just `net.fetch` from an event handler.

### Inbound webhooks

`contributes.webhooks: [{"id":"strava"}]` gives each webhook a secret address,
`/api/plugin-hooks/<id>/<hook>?key=…` (Settings → Plugins → the plugin → Webhooks; the key can be rotated).
A POST there (≤ 1 MB) reaches the plugin as the request `webhook.<hook>` with `{method, headers, query,
body}`; its reply is the HTTP answer.

### Event sync (`event-sync`)

A provider lists remote events and imports one into fpv-race-pits, then keeps it linked. Declare
`contributes.syncProvider: {"name": "AUFPV", "remoteNoun": "meeting"}` and answer `sync.listEvents`,
`sync.preview`, `sync.apply`, `sync.status`, `sync.applyChanges`, `sync.push`, `sync.unlink` (shapes in
PROTOCOL.md). The host routes `GET /api/v1/sync-providers/{id}/events` etc. to it; importing needs
`sync.write`.

## Trust, install and updates

- **Built into fpv-race-pits**, **Checked by fpv-race-pits** (bundled, or a catalogue entry whose checksum matched),
  **Not checked** (a file, a link or GitHub), **Your development copy** (developer mode).
- Installs from a `.zip` (≤ 64 MB, zip-slip/symlink/zip-bomb checks, manifest validated before anything
  changes), a link (optional `sha256`), a GitHub repository (`https://github.com/<owner>/<repo>` or
  `…/tree/<branch>`), or the catalogue (bundled plugins install offline; an online index can be set in
  `plugins.registry`). Installing a newer version updates in place; older needs `allowDowngrade`.
- **Agents never install by themselves.** An API-token or MCP caller's install is downloaded, checked and
  parked as an **approval**; the race director approves it in Settings → Plugins, seeing its permissions
  and what it adds. Agents can't grant permissions or turn developer mode on either.
- Developer mode (only the user can turn it on) loads plugins in place from folders and lets agents
  scaffold, load and reload them. Agents can only load folders inside `plugin-dev` (what they scaffolded);
  any other folder the user loads in Settings → Plugins.

## Agents

The MCP server has tools for all of it: `list_plugins`, `get_plugin`, `search_plugin_catalogue`,
`install_plugin` (asks for approval), `set_plugin_enabled`, `configure_plugin`, `run_plugin_action`,
`plugin_logs`, `scaffold_plugin`, `load_dev_plugin`, `reload_plugin`, `list_scene_sources`, and the
event-sync tools `list_remote_events`, `preview_remote_event`, `apply_remote_event`, `event_sync_status`,
`apply_sync_changes`, `push_event_results`. The `fpv-race-pits-plugins` skill
(`agent/skills/fpv-race-pits-plugins`, MCP prompt `fpv-race-pits-plugins-skill`) walks an agent through
"make me a plugin that posts the podium to our Discord" end to end.

## REST API

All under `/api/v1` (tag `plugins` in `api/openapi.yaml`): `GET/POST /plugins`, `GET/DELETE
/plugins/{id}`, `POST /plugins/{id}/{enable,disable,restart,reload}`, `PUT /plugins/{id}/permissions`,
`GET/PUT /plugins/{id}/settings`, `GET /plugins/{id}/logs`, `POST /plugins/{id}/actions/{name}`,
`GET /plugins/{id}/webhooks`, `GET /plugin-registry`, `GET /plugin-pages`, `GET /plugin-panels`,
`GET /plugin-scene-sources`, `GET /plugin-feeds`, `GET /plugin-tools`, `GET /plugin-notifications`,
`GET/PUT /plugin-dev`, `POST /plugin-dev/folders`, `POST /plugin-dev/scaffold`, `GET/POST
/plugin-approvals`, `POST /plugin-approvals/{id}/approve`, `GET /sync-providers` and
`/sync-providers/{id}/…`. Realtime topics: `plugins.status`, `plugin.event`, `plugins.notification`,
`plugins.feed`, `plugins.approval`.
