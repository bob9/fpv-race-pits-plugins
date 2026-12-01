# fpv-race-pits plugin protocol 1.2

The normative reference for plugin authors and SDKs. The Go source of truth is
`sdk/go/protocol/protocol.go`; the host is `internal/plugin`. Start with the [guide](README.md).

## 1. Transport and versions

- JSON-RPC 2.0. `stdio`: one JSON message per line on stdin/stdout (log to stderr — anything else on stdout
  is reported as a protocol error). `websocket`: text frames on `ws://<host>/api/plugin/ws` with
  `Authorization: Bearer <token>` (the token is shown when the plugin is turned on). `builtin`: in-process,
  first-party only.
- Version `major.minor`. Majors are incompatible; a minor only adds optional methods and fields. The host
  sends `protocolVersion: "1.2"` in `initialize`; a plugin answers its own (`"1.0"` and `"1.1"` plugins keep
  working — they just don't call the newer methods). A manifest that declares `"protocol": "1.2"` needs a 1.2
  host; an older host shows it as "Needs an update".
- Messages may be up to 64 MiB. Requests time out after 30 s unless stated.

## 2. Lifecycle

1. Host → `initialize` `{protocolVersion, host:{name,version,os,arch,apiUrl, api:{url,token,scopes}, demo,
   offline, clubLanguage}, plugin:{id,version,dir,dataDir}, transport, permissions:[granted], settings:{…},
   locale}` → `{protocolVersion, capabilities:{<cap>: details}, subscribe:[patterns]}`. Capabilities must be
   declared in the manifest; `timer`, `race-format`, `voice`, `ai` and `video-processor` need details, the rest
   are implied. `host.api` (1.2) is present when the manifest asks for `apiScopes` and the user allowed them (§8).
2. Host → `initialized` (notification). Start working now.
3. Host → `ping` every 15 s (3 misses = restart). Host → `settings.changed` `{settings}`.
4. Host → `shutdown` `{reason: disable|restart|exit|update}` → `{}`; exit within 5 s or be killed.

Crashes restart with back-off (1 s doubling to 60 s); 8 quick failures = "failed" until the user restarts.

Out-of-process plugins start once the app's HTTP listener is up (so `host.apiUrl` and `host.api` answer). They
get an allow-listed environment (`PATH`, `HOME`, locale, temp folders, proxies, what Windows programs need, and
`FRP_PLUGIN_ID`, `FRP_PLUGIN_DIR`, `FRP_DATA_DIR`, `FRP_HOST_VERSION`, `FRP_API_URL`) — never the app's own
settings or anyone's credentials. On Windows a plugin and the processes it starts are one job: they end together.

## 3. Plugin → host

| Method | Params → result | Needs |
| --- | --- | --- |
| `log` (request or notification) | `{level: debug\|info\|warn\|error, message, fields}` | — |
| `bus.publish` | `{topic, data}` → `{seq}` | `plugin.<id>.*`, or a topic in manifest `publish` |
| `bus.subscribe` / `bus.unsubscribe` | `{topics:[patterns]}` → `{topics}` | — |
| `settings.get` | → settings (defaults applied) | — |
| `settings.set` | `{values}` (merged, validated) → settings | — |
| `ui.registerPanel` / `ui.unregisterPanel` | Panel / `{id}` | `ui` capability |
| `store.listEvents`, `store.getEvent`, `store.listPilots`, `store.getPilot`, `store.listClubs`, `store.listStages`, `store.listRounds`, `store.listRaces`, `store.getRace`, `store.listResults` | `{id}` where needed → the API shapes | `store.read` |
| `timer.detection`, `timer.status` | see `protocol.go` | `timer` capability |
| `video.result` | `{streamId, seq, detections}` | `video-processor` + `video` |
| **`ui.notify`** (1.1) | `{message, level: info\|success\|warning\|error, title, link: "/app/path"}` → `{id}` | `notifications`; ≤ 10 a minute |
| **`feeds.publish`** (1.1) | `{feed, data}` (feed declared in `contributes.feeds`; data ≤ 256 KB) | — |
| **`net.fetch`** (1.1) | `{url, method, headers, body \| bodyBase64, timeoutMs}` → `{status, headers, body \| bodyBase64}` | `network` + host in `networkHosts` |
| **`kv.get`** (1.2) | `{collection, id, eventId?}` → `{collection, id, eventId, version, updatedAt, data}` | — |
| **`kv.put`** (1.2) | `{collection, id, eventId?, version?, data}` → `{version}` (`version` 0 = must not exist; n = must still be n) | — |
| **`kv.delete`** (1.2) | `{collection, id, eventId?, version?}` | — |
| **`kv.list`** (1.2) | `{collection, eventId?, after?, limit?}` → `{docs:[…], next?}` (id order, ≤ 500 a page) | — |
| **`api.refresh`** (1.2) | → `{url, token, scopes}` (a new token; the old one stops working) | `apiScopes` |
| **`sync.report`** (1.2, request or notification) | `{name, connected, waiting, lastSyncAt, state: synced\|sending\|waiting\|problem\|not-connected, summary, destinations:[{id, label, connected}]}` | — |
| **`health.report`** (1.2, request or notification) | `{items:[{key, name, state: ok\|warn\|error\|off, detail, href}]}` (≤ 20; kept 2 minutes) | — |
| **`auth.loopback`** (1.2) | `{label, port?}` → `{callbackUrl: "http://127.0.0.1:<port>/auth/callback", state, expiresAt}` | port ≥ 1024 |
| **`ui.setState`** (1.2) | `{key: value, …}` merged (null removes; ≤ 4 KB) → the state | — |
| **`destinations.get`** (1.2) | `{eventId}` → `{eventId, destinations:[{id, label, connected, chosen}]}` | — |

`net.fetch` rules: http(s) only; the host must match `networkHosts` (exact name, `*.domain`, or
`host:port`); the IP actually dialled may not be loopback, private, link-local, CGNAT or multicast unless
that IP, a `.local` name or `localhost` is listed literally; redirects are re-checked; `Host`, `Cookie`,
`Connection`, `Content-Length` request headers are dropped and `Set-Cookie` is never returned; replies are
cut at 4 MB.

Errors: `-32000` permission denied, `-32001` not supported, `-32002` not initialised, `-32004` not found,
`-32005` busy, `-32006` unavailable, `-32009` invalid state (a KV version conflict carries `data: {version}`; KV
full), `-32602` invalid params, `-32601` method not found.

## 4. Host → plugin

| Method | Sent when | Capability |
| --- | --- | --- |
| `event` (notification) `{seq, time, topic, data}` | a subscribed bus message | — |
| `action.<name>` `params` → any JSON | a button, `POST /plugins/{id}/actions/{name}`, a page form, an agent tool | declared in `actions` |
| `webhook.<id>` `{method, headers, query, body}` → any JSON (the HTTP reply) | `POST /api/plugin-hooks/<plugin>/<id>?key=…` | declared in `contributes.webhooks` |
| `scenes.variables` `SceneContext` → `{name: value}` | resolving scene URLs (3 s timeout, optional) | `scene-source` |
| `sync.listEvents` `{search, from, to, status}` → `{events:[SyncRemoteEvent], suggested}` | the event picker | `event-sync` |
| `sync.preview` `{remoteId, eventId?}` → `SyncPreview` | preview (must not change anything) | `event-sync` |
| `sync.apply` `{remoteId, eventId?}` → `SyncState` | import / re-sync | `event-sync` + `sync.write` |
| `sync.status` `{eventId}` → `SyncState` | status | `event-sync` |
| `sync.applyChanges` `{eventId, version}` → `SyncState` | apply reviewed remote changes | `event-sync` + `sync.write` |
| `sync.push` `{eventId}` → any | send results now | `event-sync` |
| `sync.unlink` `{eventId}` → any | stop syncing (keep local data) | `event-sync` |
| `timer.*`, `format.*`, `points.calculate`, `tts.*`, `ai.*`, `video.*`, `platform.*`, `hardware.*` | see `protocol.go` | the matching capability |
| **`platform.status`** → `{id, name, linked, status:{state: linked\|syncing\|offline\|error\|unlinked, summary, queueLength, failed, lastSyncAt}, pageUrl}` | `GET /platforms` (3 s timeout) | `platform` |
| **`netmode.resume`** (1.2, notification) | offline mode went off: send what waited | — |
| **`auth.callback`** (1.2) `{state, code, query, _caller}` → `{ok, message, to}` | the browser came back from an `auth.loopback` sign-in | — |
| **`migrate.adopted`** (1.2, notification) `{collections:{kvCollection: count}, settings:[…]}` | once, after the host handed over a built-in predecessor's data (§8) | — |
| **`destinations.changed`** (1.2, notification) `{eventId, destinations:[…]}` | the race director changed where an event's results go | — |

1.2: `action.<name>`, `sync.*` and `auth.callback` params carry `_caller: {lang, role, origin, port}` — answer in
`lang`; `port` is where the browser reached the app (pass it to `auth.loopback`). `sync.push` params carry
`destinations`: the ids of the plugin's `contributes.destinations` the event's results go to (`[]` = nowhere;
null when it declares none).

`SceneContext`: `{eventId, raceId, roundId, classId, clubId, heat: current|next|last, baseUrl}`.

`SyncRemoteEvent`: `{remoteId, name, date, endDate, club, venue, status: upcoming|today|past, pilots,
rounds, current, eventId|null, eventName}`.

`SyncPreview`: `{remoteId, name, date, version, eventId|null, eventName, linked, counts:{pilots, scratched,
matched, new, classes, rounds, heats}, classes:[{name, action: create|link}], pilots:[{name, class, match:
linked|callsign|close|ambiguous|new, pilotName, video, band, channel, frequencyMHz, scratched}],
rounds:[{name, stage, class, format, creates, heats:[{name, seats:[{pilot, channel, frequencyMHz}]}],
heatsNote}], changes:[SyncChange], warnings:[str]}`.

`SyncState`: `{eventId, remoteId, remoteName, version, linkedAt, appliedAt, checkedAt, incoming:[SyncChange],
incomingVersion, outgoing:[SyncChange], conflict, lastError, summary}`; `SyncChange`: `{op, description,
skipped, reason}`. A provider must never reshuffle heats that are under way or run; say so with
`skipped: true` and a `reason`.

## 5. Manifest `contributes`

See [plugin.schema.json](plugin.schema.json) for every field. Summary:

```json
"contributes": {
  "pages":         [{ "id", "title", "icon", "section": "main|tools|event|settings", "path" | "action"+"form", "description" }],
  "sceneSources":  [{ "id", "name", "description", "url", "width", "height", "transparent", "slots": [], "tags": [], "params": [{ "name", "description", "values" }] }],
  "sceneProfiles": [{ "id", "name", "description", "appliesTo": { "raceTypes": [], "classes": [] }, "slots": { "<slot>": "<sceneSourceId>" } }],
  "feeds":         [{ "id", "name", "description", "schema" }],
  "tools":         [{ "name", "title", "description", "action", "scope", "readOnly", "destructive", "consent" }],
  "webhooks":      [{ "id", "title", "description" }],
  "syncProvider":  { "name", "description", "remoteNoun", "pushesResults" },
  "slots":         [{ "slot", "kind": "button|link|status|text|panel|source", "label", "icon", "page" | "action" | "to", "when", "order", "context" }],
  "commands":      [{ "id", "label", "group", "icon", "keywords", "page" | "action" | "to", "when" }],
  "sources":       [{ "id", "label", "kinds": ["registration|media|import|elrs-uid|elrs-layout"], "clubImport", "hint" }],
  "destinations":  [{ "id", "name", "description" }]
}
```

1.2 also adds, at the top level: `"apiScopes": [...]`, `"adopt": {"collections": {…}, "settings": {…}}`, and
`actions[].hidden`.

## 6. Resolved scene sources (`GET /api/v1/plugin-scene-sources`)

The stream director consumes this shape:

```json
{
  "context": { "eventId": "…", "raceId": "", "baseUrl": "http://192.168.1.20:8055" },
  "slots": ["starting-soon", "up-next", "lineup", "race", "results", "leaderboard", "qualifying", "bracket", "podium", "break", "ending"],
  "raceTypes": ["practice", "qualifying", "time-trials", "finals", "any"],
  "sources": [{
    "key": "au.org.aufpv.platform/qualboard", "pluginId": "au.org.aufpv.platform", "pluginName": "AUFPV platform",
    "id": "qualboard", "name": "Qualifying board", "description": "…",
    "url": "https://club.example/overlay/qualboard?event=41", "urlTemplate": "{aufpvSite}/overlay/qualboard?event={aufpvEventId}",
    "width": 1920, "height": 1080, "transparent": true, "slots": ["qualifying", "leaderboard"], "tags": ["qualifying"],
    "params": [{ "name": "class", "description": "Only one class (its id or name)." }], "ready": true, "missing": []
  }],
  "profiles": [{
    "key": "au.org.aufpv.platform/aufpv-qualifying", "pluginId": "…", "pluginName": "AUFPV platform",
    "id": "aufpv-qualifying", "name": "AUFPV qualifying", "description": "…",
    "appliesTo": { "raceTypes": ["qualifying", "time-trials"], "classes": [] },
    "slots": { "leaderboard": { "…": "a resolved source, as above" } }
  }]
}
```

A profile applies when the race type of the round on track is in `appliesTo.raceTypes` (empty or `any` =
always) and its class is in `appliesTo.classes` (empty = every class); when several apply, the most
specific wins (classes, then race types). A slot with no scene falls back to the director's default scene.

## 7. Panel bridge (sandboxed pages)

Pages and panels run in `<iframe sandbox="allow-scripts allow-forms allow-popups allow-modals">` and are
served with `Content-Security-Policy: sandbox …`: an opaque origin, no cookies, storage or API access.
Messages (always check `event.source === parent`):

- page → host: `{type:'fpvracepits:ready'}`, `{type:'fpvracepits:action', requestId, action, params}` (this plugin's
  actions only), `{type:'fpvracepits:resize', height}` (inline panels, 160–2000 px).
  1.2: `{type:'fpvracepits:navigate', to}` (app paths only), `{type:'fpvracepits:toast', title, description, tone}`,
  `{type:'fpvracepits:confirm', requestId, title, description, confirmLabel, destructive}` (host-native),
  `{type:'fpvracepits:close', result}` (dialog pages), `{type:'fpvracepits:copy', text}`,
  `{type:'fpvracepits:api', requestId, method, path, body}` (REST under /api/v1 with the plugin's own scopes, §8;
  never the routes that install or approve plugins, mint tokens or sign in), `{type:'fpvracepits:subscribe', topics}`
  (the plugin's own topics, plus public ones with the `stream` scope).
- host → page: `{type:'fpvracepits:init', pluginId, panelId, theme, mode}` — 1.2 adds `tokens` (every design token),
  `locale`, `context` (the slot's: eventId, pilotId, bracketId …), `route {path, query, hash}` and `user {role}` —
  `{type:'fpvracepits:theme', theme, tokens, mode}`, `{type:'fpvracepits:event', topic, data, seq}` (`plugin.<id>.*`
  and subscribed topics), `{type:'fpvracepits:action-result', requestId, ok, result|error}`; 1.2:
  `{type:'fpvracepits:confirm-result', requestId, ok}`, `{type:'fpvracepits:api-result', requestId, ok, status,
  data|error}`.

## 8. Protocol 1.2: REST access, storage, offline mode, sign-in, signed packages

**REST with the plugin's own token.** `"apiScopes"` in plugin.json names scopes from the API-token catalogue
(`GET /api/v1/auth/scopes`; never `admin`, `plugins` or `pilot`). The user allows each as the permission
`api:<scope>`. On every start the host mints a token with exactly the allowed scopes — usable from this computer
only (a WebSocket plugin: from its own address), named `plugin:<id>` in Settings → API tokens, and what it changes
shows as made by "plugin <name>" — and hands it over only in `initialize.host.api {url, token, scopes}`. It is
revoked when the plugin stops, is turned off or uninstalled; `api.refresh` gives a new one (the SDKs do it on a
401). A route outside the scopes answers `403 insufficient-scope`. The plugin's sandboxed pages call the API with
a token of the same scopes (§7 `api`), given only to viewers who may already do everything the plugin may.

**Storage (`kv.*`).** Documents in the app database (so in its backups), collection names `[a-z0-9._-]`, ids
`[A-Za-z0-9._:@-]`, up to 8 MB each and 64 MB per plugin. `eventId` scopes a document to an event: it is deleted
with the event. `version` makes writes safe: put with the version you read. The plugin's data folder is deleted on
uninstall; its KV stays until the user removes its data (`DELETE /api/v1/plugins/{id}/data`).

**Taking over a built-in's data (`adopt`).** For a plugin that replaces a built-in with the same id:
`"adopt": {"collections": {"<legacy>" or "<legacy>/<docId>": "<kv collection>"}, "settings": {"<key>": "<kv
collection>/<id>"}}`. The host copies it into the plugin's KV once, before `initialize` — only for a package
signed with the fpv-race-pits plugin key, and only what the app lists for that plugin (never core data) — records
it, and sends `migrate.adopted`. The legacy data stays until a later cleanup.

**Offline mode.** `host.offline` says it is on; the bus topic `network.mode` (subscribe to it) says when it
changes; `netmode.resume` says it went off. `net.fetch` fails at once while it is on. `sync.report` puts the
plugin's sync in the header and Settings next to the club website's. A plugin with its own HTTP client checks
`offline` itself.

**Health and platforms.** `health.report` lines show on the plugin's card and the director's system health.
A `platform` plugin answers `platform.status`, listed by `GET /api/v1/platforms`.

**Sign-in through this computer's browser.** In an action, call `auth.loopback {label, port: _caller.port}`,
put `callbackUrl` and `state` in your sign-in request and open it. The browser comes back to
`http://127.0.0.1:<port>/auth/callback?state&code`; the app posts it to `POST /api/v1/auth/callback` and the host
sends `auth.callback` to the plugin that asked (each state works once, for 15 minutes).

**UI state, slots and commands.** `ui.setState {linked: true}` sets what `contributes.slots` and
`contributes.commands` `when` conditions read (forgotten when the plugin stops). Hidden actions
(`actions[].hidden`) are for the plugin's own pages.

**Where results go.** A plugin that sends results somewhere declares `contributes.destinations`. When more than
one destination is connected (the club website, AUFPV …) the race director can untick some per event
(`GET/PUT /api/v1/events/{eventId}/results-destinations`). `sync.push` names the chosen ones; a plugin that pushes
by itself reads them with `destinations.get` and hears `destinations.changed`. `sync.report.destinations` says
which are connected and how to name them ("AUFPV · FPV Rebels").

**Signed packages.** A registry entry can list one package per platform, e.g. GitHub release assets of a
repository that need not hold the plugin's source:

```json
{ "id": "com.example.results", "name": "Results", "version": "1.0.0", "protocol": "1.2", "minHostVersion": "2.0.0",
  "signedBy": "<key id>",
  "artifacts": { "darwin-arm64": { "url": "https://github.com/…/releases/download/results-v1.0.0/com.example.results-1.0.0-darwin-arm64.zip",
                                   "sha256": "…", "size": 9123456, "minisig": "com.example.results-1.0.0-darwin-arm64.zip.minisig" },
                 "windows-amd64": { … }, "linux-amd64": { … } } }
```

The app checks the size and sha256, then the minisign signature against the plugin keys built into it (not the
app's release key), whose trusted comment must be exactly `plugin:<id> <version> <os>-<arch> sha256:<hex>`. Only
then is it "Checked by fpv-race-pits"; an entry's own `verified` counts for nothing. Downgrades still need
`allowDowngrade`. Entries without `downloadUrl` are ignored by apps older than 1.2. Checked packages are cached, so
a laptop that fetched one online installs it offline. The app reads the catalogue at start and every 6 hours,
installs the plugins it wants (`plugins.wanted`, or one this computer had that is missing), and installs signed
updates by itself — never while a heat is staged or running (they wait for the race to end), never one that asks
for more than the user allowed, and not at all when the user turns automatic updates off for that plugin
(`PUT /api/v1/plugins/{id}/auto-update`).

## 9. Plugin types and finding plugins

plugin.json and registry.json entries share these fields: `type` (`integration`, `timer`, `scene`, `overlay`,
`theme`, `voice`, `ai-tool`, `other`; default from the capabilities), `categories`, `keywords`, `screenshots`
(files in the package, or https addresses in a registry entry), `sourceUrl` and `minAppVersion` (the lowest
fpv-race-pits it runs on; `minHostVersion` still works). Registry entries add `downloads`, `publishedAt` and
`updatedAt` for sorting. `GET /api/v1/plugin-registry?search=&type=&category=&sort=name|popular|new|updated` finds
them (every search word must appear in the name, description, keywords, categories, author or type);
`GET /api/v1/plugin-registry/{id}` is one entry's detail, with `permissionDetails` in plain words.

**Content only.** A `theme`, `scene` or `overlay` plugin with no `entry` runs no code: no process, permissions,
token or actions. Its `contents: {"skins": ["looks/club.frpskin"], "views": ["screens/finals.frpview"]}` are
imported when it is turned on (skins into the club's looks, screens into custom screens) and taken out when it is
turned off, updated or removed (one still in use stays). Its `contributes.sceneSources`/`sceneProfiles` and pages
work as for any plugin. Its registry artifact may be one package for every platform: `"artifacts": {"any": {…}}`,
signed with the trusted comment `plugin:<id> <version> any sha256:<hex>`.
