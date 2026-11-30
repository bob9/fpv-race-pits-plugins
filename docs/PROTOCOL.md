# fpv-race-pits plugin protocol 1.1

The normative reference for plugin authors and SDKs. The Go source of truth is
`sdk/go/protocol/protocol.go`. Start with the [guide](README.md).

## 1. Transport and versions

- JSON-RPC 2.0. `stdio`: one JSON message per line on stdin/stdout (log to stderr — anything else on stdout
  is reported as a protocol error). `websocket`: text frames on `ws://<host>/api/plugin/ws` with
  `Authorization: Bearer <token>` (the token is shown when the plugin is turned on). `builtin`: in-process,
  first-party only.
- Version `major.minor`. Majors are incompatible; a minor only adds optional methods and fields. The host
  sends `protocolVersion: "1.1"` in `initialize`; a plugin answers its own (`"1.0"` plugins keep working —
  they just don't call the 1.1 methods).
- Messages may be up to 64 MiB. Requests time out after 30 s unless stated.

## 2. Lifecycle

1. Host → `initialize` `{protocolVersion, host:{name,version,os,arch,apiUrl}, plugin:{id,version,dir,dataDir},
   transport, permissions:[granted], settings:{…}, locale}` → `{protocolVersion, capabilities:{<cap>: details},
   subscribe:[patterns]}`. Capabilities must be declared in the manifest; `timer`, `race-format`, `voice`, `ai`
   and `video-processor` need details, the rest are implied.
2. Host → `initialized` (notification). Start working now.
3. Host → `ping` every 15 s (3 misses = restart). Host → `settings.changed` `{settings}`.
4. Host → `shutdown` `{reason: disable|restart|exit|update}` → `{}`; exit within 5 s or be killed.

Crashes restart with back-off (1 s doubling to 60 s); 8 quick failures = "failed" until the user restarts.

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

`net.fetch` rules: http(s) only; the host must match `networkHosts` (exact name, `*.domain`, or
`host:port`); the IP actually dialled may not be loopback, private, link-local, CGNAT or multicast unless
that IP, a `.local` name or `localhost` is listed literally; redirects are re-checked; `Host`, `Cookie`,
`Connection`, `Content-Length` request headers are dropped and `Set-Cookie` is never returned; replies are
cut at 4 MB.

Errors: `-32000` permission denied, `-32001` not supported, `-32002` not initialised, `-32004` not found,
`-32006` unavailable, `-32009` invalid state, `-32602` invalid params, `-32601` method not found.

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
  "syncProvider":  { "name", "description", "remoteNoun", "pushesResults" }
}
```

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
  actions only), `{type:'fpvracepits:resize', height}`.
- host → page: `{type:'fpvracepits:init', pluginId, panelId, theme, mode}`, `{type:'fpvracepits:theme', theme, mode}`,
  `{type:'fpvracepits:event', topic, data, seq}` (`plugin.<id>.*` only), `{type:'fpvracepits:action-result',
  requestId, ok, result|error}`.
