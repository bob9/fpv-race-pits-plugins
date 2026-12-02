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
| **`signin.grant`** (1.2) | `{site}` → the sign-in `{site, issuer, scope, person, laptopName, allClubs, clubs:[{id, name, national, resource, canPublish, …}], revoked:{address: message}, signInAgain, signedInAt, updatedAt}`, or `null` when signed out (§8) | a site in `contributes.signInSites` |
| **`signin.token`** (1.2) | `{site, resource, invalidate?}` → `{token, expiresAt}` (`resource` "" = the sign-in's first club) | a site in `contributes.signInSites` |
| **`signin.refreshClubs`**, **`signin.signOut`** (1.2) | `{site}` | a site in `contributes.signInSites` |
| **`signin.markRevoked`**, **`signin.clearRevoked`** (1.2) | `{site, resource, message?}` | a site in `contributes.signInSites` |
| **`signin.setPerson`** (1.2) | `{site, person:{id, name, callsign}}` | a site in `contributes.signInSites` |
| **`pronounce.fromSite`** (1.2) | `{site, pilotId, change:{text, audioUrl, updatedAt, updatedBy: pilot\|official, byName}}` → `{applied}` | a site in `contributes.pronunciationSites` |
| **`pronounce.flush`** (1.2) | `{pilotId?}` (none = every pilot) | `contributes.pronunciationSites` |

`net.fetch` rules: http(s) only; the host must match `networkHosts` (exact name, `*.domain`, or
`host:port`); the IP actually dialled may not be loopback, private, link-local, CGNAT or multicast unless
that IP, a `.local` name or `localhost` is listed literally; redirects are re-checked; `Host`, `Cookie`,
`Connection`, `Content-Length` request headers are dropped and `Set-Cookie` is never returned; replies are
cut at 4 MB.

Errors: `-32000` permission denied, `-32001` not supported, `-32002` not initialised, `-32004` not found,
`-32005` busy, `-32006` unavailable, `-32009` invalid state (a KV version conflict carries `data: {version}`; KV
full; a sign-in site's refusal carries `data: {error, message}`), `-32011` not signed in, `-32012` sign in again
(§8, sign-in sites), `-32602` invalid params, `-32601` method not found.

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
| **`signin.describe`** (1.2) `{site, lang}` → `{base, scope, about:{intro, title, points:[{title, text}]}, otherWays, createClub}` | the sign-in screen needs the site (3 s timeout; an answer is kept a minute) | `contributes.signInSites` |
| **`signin.changed`** (1.2, notification) `{site, kind: signedIn\|signedOut\|changed, grant}` | the site's sign-in on this laptop changed | `contributes.signInSites` |
| **`history.clubs`** (1.2) `{source, _caller}` → `[{key, name, address, live}]` | the club history lists the sites (10 s timeout) | `contributes.historySources` |
| **`history.past`** (1.2) `{source, clubKey, offset, _caller}` → `{events:[PastEvent], more}` | a club's past race days (30 s) | `contributes.historySources` |
| **`history.results`** (1.2) `{source, clubKey, eventId, _caller}` → `HistoryResults` | someone keeps a race day's results (30 s) | `contributes.historySources` |
| **`pronounce.push`** (1.2) `{site, pilotId, change}` → `{applied, now?}` | a pilot's pronunciation changed here or on another site (30 s) | `contributes.pronunciationSites` |

1.2: `action.<name>`, `sync.*`, `history.*` and `auth.callback` params carry `_caller: {lang, role, origin, port}` —
answer in `lang`; `port` is where the browser reached the app (pass it to `auth.loopback`). `sync.push` params carry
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
  "pages":         [{ "id", "title", "icon", "section": "main|tools|event|settings", "nav", "path" | "action"+"form", "description",
                      "titles", "descriptions" }],
  "sceneSources":  [{ "id", "name", "description", "url", "width", "height", "transparent", "slots": [], "tags": [], "params": [{ "name", "description", "values" }] }],
  "sceneProfiles": [{ "id", "name", "description", "appliesTo": { "raceTypes": [], "classes": [] }, "slots": { "<slot>": "<sceneSourceId>" } }],
  "feeds":         [{ "id", "name", "description", "schema" }],
  "tools":         [{ "name", "title", "description", "action", "scope", "readOnly", "destructive", "consent" }],
  "webhooks":      [{ "id", "title", "description" }],
  "syncProvider":  { "name", "description", "remoteNoun", "pushesResults" },
  "slots":         [{ "slot", "kind": "button|link|status|text|panel|source|create-at", "id", "label", "icon", "page" | "action" | "to", "when",
                      "order", "context", "replacesDefault", "bare", "note", "registration", "labels" }],
  "commands":      [{ "id", "label", "labels", "group", "icon", "keywords", "page" | "action" | "to", "when" }],
  "sources":       [{ "id", "label", "kinds": ["registration|media|import|elrs-uid|elrs-layout|pilot-link"], "clubImport", "hint", "hints" }],
  "destinations":  [{ "id", "name", "description" }],
  "signInSites":   [{ "id", "name", "order" }],
  "historySources": [{ "id", "name" }],
  "pronunciationSites": [{ "id", "name" }]
}
```

1.2 also adds, at the top level: `"apiScopes": [...]`, `"adopt": {"collections": {…}, "settings": {…}}`, and
`actions[].hidden`; and `pages[].nav`: `false` gives a page no menu entry — one a slot shows (a panel, a dialog) or a
command opens (an older app ignores it and lists the page). Manifest words people read have translations
by language next to them — `labels` (slots, commands), `titles` and `descriptions` (pages), `hints` (sources), e.g.
`"label": "From a club event", "labels": {"de": "Aus einem Club-Event", "pt-BR": "De um evento do clube"}`: the app
shows the viewer's (`pt-BR`, then `pt`), else the word as written.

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

Pages and panels run in `<iframe sandbox="allow-scripts allow-forms allow-popups allow-popups-to-escape-sandbox
allow-modals">` and are served with `Content-Security-Policy: sandbox …` (the same list): an opaque origin, no
cookies, storage or API access. A tab a page opens (`window.open`, a `target="_blank"` link: a site's sign-in) is a
normal tab with its own cookies and storage — it doesn't inherit the sandbox. Files in `ui.static` are public and served
with `Access-Control-Allow-Origin: *`, so a page may load its own module scripts, lazy chunks and fonts with CORS
(the app's API sends no such header: a page reaches it only through the bridge's `api`).
Messages (always check `event.source === parent`):

- page → host: `{type:'fpvracepits:ready'}`, `{type:'fpvracepits:action', requestId, action, params}` (this plugin's
  actions only), `{type:'fpvracepits:resize', height}` (inline panels, 160–2000 px; 1.2: `0` folds the panel away
  when the page has nothing to show, and a `bare` slot panel — no border, surface or shadow, for a page that draws
  its own cards — has no minimum).
  1.2: `{type:'fpvracepits:navigate', to}` (app paths only), `{type:'fpvracepits:toast', title, description, tone}`,
  `{type:'fpvracepits:confirm', requestId, title, description, confirmLabel, destructive}` (host-native),
  `{type:'fpvracepits:close', result}` (dialog pages; a panel in a screen that ends — Send to a site — closes it),
  `{type:'fpvracepits:copy', text}`,
  `{type:'fpvracepits:api', requestId, method, path, body, headers, file, contentType}` (REST under /api/v1 with the
  plugin's own scopes, §8; never the routes that install or approve plugins, mint tokens or sign in; `headers` may
  carry `Idempotency-Key` and `If-Match`, nothing else; `file: {data, name, field, fields, type}` uploads `data` — a
  Blob, File, ArrayBuffer or typed array — as multipart/form-data, `field` default `file`, `fields` the form's other
  values; a `body` that is bytes goes as it is with `contentType`, anything else as JSON), `{type:'fpvracepits:subscribe', topics}`
  (the plugin's own topics, plus public ones with the `stream` scope), `{type:'fpvracepits:current-event', eventId}`
  (make it this device's current event, as the event switcher does — e.g. the event a sync just made).
- host → page: `{type:'fpvracepits:init', pluginId, panelId, theme, mode}` — 1.2 adds `tokens` (every design token),
  `locale`, `context` (the slot's: eventId, pilotId, bracketId …), `route {path, query, hash}` and `user {role}` —
  `{type:'fpvracepits:theme', theme, tokens, mode}`, `{type:'fpvracepits:event', topic, data, seq}` (`plugin.<id>.*`
  and subscribed topics), `{type:'fpvracepits:action-result', requestId, ok, result|error}`; 1.2:
  `{type:'fpvracepits:confirm-result', requestId, ok}`, `{type:'fpvracepits:api-result', requestId, ok, status,
  headers, data|error}` (`headers`: the reply's `etag`, `location` and `content-type` when it has them — keep the
  `etag` for the next `If-Match`), `{type:'fpvracepits:context', context}` (the context changed after init: the current event, the
  screen's own).

Every page's `context` (a slot's panel or dialog, a full page at `/plugins/{id}/pages/{page}`, an operator panel)
carries `currentEventId` — the event this device works on, or `null` — and, when the slot names no event of its own,
`eventId` set to it. A full page gets the plugin's `apiToken` and scopes as a slot's page does.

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
sends `auth.callback` to the plugin that asked (each state works once, for 15 minutes). Its answer `{ok, message,
to}` is what the page shows: "Signed in" (or that it didn't work) with your `message` in the person's language, and
Continue to `to` (an app path, e.g. your settings page).

**UI state, slots and commands.** `ui.setState {linked: true}` sets what `contributes.slots` and
`contributes.commands` `when` conditions read (forgotten when the plugin stops). A slot contribution with
`replacesDefault: true` (a button, link, status or panel) stands in for the slot's own content — the core's card or
button — while it shows (its `when` holds). Hidden actions
(`actions[].hidden`) are for the plugin's own pages: `POST /api/v1/plugins/{id}/actions/{name}` (and the bridge's
`action`) takes params up to 32 MiB for one and waits up to 5 minutes for its answer — a file as base64, a long
sync (`protocol.HiddenActionMaxBody`, `HiddenActionTimeout`). Other actions: 1 MiB and 30 s.

**Slots.** Named places on core screens; each passes a context (pick keys with `context`):

| slot | where | context |
| --- | --- | --- |
| `app.notices` | every operator screen (a panel that draws nothing listens) | — |
| `events.list.actions`, `events.list.empty`, `events.new.actions` | Events header, its empty state, New event's footer | — |
| `events.list.sites` | All events → Your clubs: a website, its clubs and events | `localIds`, `syncs` |
| `events.event.sendTo` | an event's Send to a site dialog (`close` ends it) | `eventId, name, date` |
| `events.new.pilotSources` | New event → Who's flying? (`source`: a dialog page) | — |
| `events.new.createAt` | New event for a club on the plugin's site (`create-at`) | — |
| `events.sync.status` | "Syncs with" (a `status` here reports, below) | — |
| `rounds.empty` | Rounds empty state | `eventId` |
| `brackets.bracket.status` | under a published bracket | `bracketId, seeds, titles` |
| `elrs.setup.actions`, `elrs.promo` | ELRS goggle setup | `linked` |
| `checkin.importSources` | Pilots & check-in (`?import=1` opens the first one's page) | `eventId`, `autoFetch` |
| `pilots.empty`, `pilot.badges` | pilot database empty state, a pilot's badges | `pilot` (badges) |
| `settings.website.sections` | Settings → Website & sharing | — |

A `status` action answers `{text, tone, href, linkLabel}`. In `events.sync.status` it answers how the plugin's site is
sending instead, and nothing is drawn: `{key, site, state: ok|sending|waiting|attention, waiting, problem, lastSyncAt,
addresses: {club: host}, fix: {label, to} | {label, action}}` (`key`: the results destination, `<pluginId>/<id>` or
just its id; a `fix.action` is one of the plugin's actions, run with `{}`, its `{message}` toasted; `null`: nothing
to say). It's asked every 30 s and when the plugin publishes on its own topics.

In `events.list.sites`, `localIds` are this laptop's event ids and `syncs` each one's sync line by id — `{state:
off|ok|sending|waiting|attention, words, sentence}` in the viewer's language, what the app's own rows say ("On this
laptop · 3 waiting to send") — updated as they change (`fpvracepits:context`).

In `checkin.importSources` a `button` with a `page` is an import: `/pilots?import=1` (a command, another page's
`next`) opens the first one's dialog — its context's `autoFetch` is true with `&fetch=1` — and an empty roster offers
it next to Paste a list.

A `create-at` (`events.new.createAt`) is "New event for {club}" on the plugin's site: link to
`/events/new?for=<pluginId>/<id>&club=<id there>&name=<club>&site=<address>`. New event says the `note` action's
`{text}` (params `{club: {club, clubName, site}}`) under its heading, offers "Pilots can register on …" when
`registration` is true, and once the event exists here runs `action` with `{eventId, club, options:
{openRegistration}}` → `{note?, warning?, next?}` (`note`: something to know; `warning`: it couldn't; `next`: an app
path to go to).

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

### Sign-in sites

A plugin for a results site that signs people in with OAuth (AUFPV) doesn't run the sign-in itself: it declares the
site, and the app puts "Sign in with …" on its sign-in screen next to fpv-race-pits.com, runs the sign-in with its
own client (`fpv-race-pits-app`: the browser on this laptop, or a code typed on another device; the person's club
picked from the site's list of places to sign in) and keeps the sign-in in the app's secrets. The plugin asks for a
club's access token when it calls that club. The refresh token never leaves the app: the sites rotate it on every
use, so a copy would only get the sign-in revoked.

```json
"protocol": "1.2",
"contributes": { "signInSites": [{ "id": "aufpv", "name": "AUFPV", "order": 10 }] }
```

- `id` is a lowercase slug (`[a-z][a-z0-9-]`). `fpv-race-pits` is the app's own; an id another installed plugin (or
  the app itself) already has can't be installed (`sign-in-site-taken`). `order` places it among the sites
  (fpv-race-pits.com is 0; none = 100).
- The site is on the sign-in screen while the plugin runs (installed, turned on, started) and goes when it stops, is
  turned off or uninstalled. The sign-in stays on this laptop: the next start is signed in again. Only a field
  laptop has a sign-in screen; elsewhere `signin.*` answers `-32006`.
- **`signin.describe {site, lang}`** says what the app can't know: `base` (where
  `<base>/.well-known/oauth-authorization-server` is: https, or http on this computer only; never fpv-race-pits.com's
  own sign-in), `scope` (empty = `timing:publish timing:events offline_access`), `about` (one line under the button
  and a few points behind "How … works", in `lang`), `otherWays` (the app page with other ways to connect, e.g. a
  club key; read once each time the plugin starts; default its settings page) and `createClub` (the site's page for
  a new club). It is asked once when the plugin starts — the site shows after the answer, or after 3 s without one —
  then when the screen needs it, at most once a minute; when the plugin doesn't answer, its last good answer is used.
  The person's club is picked from the list the site's metadata names (`timing_sites_endpoint`, else
  `<base>/oauth/timing/sites`) when the metadata lists the app's client.
- **`signin.changed {site, kind, grant}`**: `signedIn` after a sign-in (save the clubs, ask the site who signed in
  and pass it to `signin.setPerson`), `changed` when the clubs, a club's refusal or "sign in again" changed, and
  `signedOut`. `grant` is what `signin.grant` returns.
- **`signin.token {site, resource}`** is the club's current token (refreshed when it has under 5 minutes left). When
  the club refuses it (401 `invalid_token`), ask again with `invalidate: "<that token>"` for a fresh one. A 403
  `permission_revoked` from the club goes to `signin.markRevoked` (the sign-in screen says so until the person signs
  in again); `signin.clearRevoked` when it accepts again. Errors: `-32011` not signed in and `-32012` sign in again
  (the person signs in on the sign-in screen; keep what waits), `-32009` the site refused that club (`data: {error:
  invalid_target|permission_revoked|two_factor_required|…, message}`), `-32006` the site can't be reached, `-32000`
  a site the plugin didn't declare.
- `signin.refreshClubs` asks the site for the clubs now (one just made on the website); `signin.signOut` signs out
  as the screen's Sign out does.
- Go SDK: `OnSignInDescribe`, `OnSignInChanged`, `SignInGrant`, `SignInToken`, `SignInRefreshClubs`,
  `SignInMarkRevoked`, `SignInClearRevoked`, `SignInSetPerson`, `SignInSignOut`, `ErrSignedOut`, `ErrSignInAgain`,
  `SignInRefused`, and `SignInTransport`, an `http.RoundTripper` that puts the club's token on requests to the
  club's own address, asks once more with `invalidate` after a 401 (or 400 `choose_club`) and records
  `permission_revoked`. The JS and Python SDKs have no helpers for these yet: use `call("signin.token", {…})` and
  `handle("signin.describe", fn)`.

### Club history sources

The app's club history lists, for each connected website, the clubs this laptop can read there and their race days
that are over; a person can keep a race day's results on the laptop to read any time, offline too. A plugin adds its
site with `"contributes": {"historySources": [{"id": "aufpv", "name": "AUFPV"}]}` (`"protocol": "1.2"`; one plugin
per id, never `fpv-race-pits`; install refuses a taken one with `history-source-taken`). While the plugin runs the
host asks it when someone looks:

- `history.clubs {source}` → `[{key, name, address, live}]` — `key` is the site's stable key for the club, `live`
  the club this laptop publishes to there (10 s).
- `history.past {source, clubKey, offset}` → `{events:[{id, title, date, endDate, startsAt, classes, heats, pilots,
  results, url}], more}` — newest first from `offset`, a page at a time; `results` says there is something to keep
  (30 s).
- `history.results {source, clubKey, eventId}` → `{clubName, address, event, pilots:[{id, callsign, name, country,
  photoUrl, localPilotId}], standings:[{class, group, status, rows:[{pilotId, position, laps, bestLapMs, best3Ms,
  totalMs, heats, fastestLap, points, dnf, dns, qual}]}], rounds:[{name, class, heats:[{number, bracket, status,
  startedAt, targetLaps, entries:[{pilotId, channel, position, points, laps, totalMs, bestLapMs, lapTimes}]}]}]}`
  (30 s). Set `localPilotId` (this laptop's pilot) only by the site's own pilot id, never by name.
- Each carries `_caller` (answer in its `lang`). Errors: `-32004` no such club (or race day), `-32001` the site
  doesn't share that race day's results with the app (shown as such; your message is used), anything else "can't
  reach the site".

When the plugin stops the site leaves the club history; what people kept stays.

### Pronunciation sites

The laptop keeps a pilot's name pronunciation the same here, on fpv-race-pits.com and on the sites plugins add
(`"contributes": {"pronunciationSites": [{"id": "aufpv", "name": "AUFPV"}]}`, `"protocol": "1.2"`; one plugin per
id, never `fpv-race-pits`; `pronunciation-site-taken`). Newest wins; on the same time the pilot's own edit beats an
official's. Only the text travels: a pilot's own recording is never uploaded or removed.

- **`pronounce.push {site, pilotId, change:{text, audioUrl, updatedAt, updatedBy, byName, from}}`** → `{applied,
  now?}`: a change made on this laptop (`from: "app"`) or on another site; `pilotId` is this laptop's pilot. Answer
  `applied`, or `now` — what the site holds when it kept a newer one (the app takes it). Answer `-32004` when the
  pilot isn't on the site (nothing to tell it); any other error (the site can't be reached) keeps the change waiting.
- **`pronounce.fromSite {site, pilotId, change}`** → `{applied}`: your site's pronunciation (e.g. after reading the
  club's members, between heats). `updatedAt` is required; it is taken when it wins, goes to the pilot here and on to
  the other sites.
- **`pronounce.flush {pilotId?}`**: tell the sites what waited (after your site was offline).
- While the plugin is stopped its site isn't told anything; what changes meanwhile waits and goes once it runs again
  (and something flushes).

Go SDK: `OnHistory(HistoryProvider)` (with `ErrNoSuchClub`, `ErrHistoryNotShared`), `OnPronouncePush` (with
`ErrPilotNotThere`), `PronounceFromSite`, `PronounceFlush`. The JS and Python SDKs have no helpers for these yet: use
`handle("history.clubs", fn)`, `call("pronounce.fromSite", {…})` and so on.

## 9. Plugin types and finding plugins

plugin.json and registry.json entries share these fields: `type` (`theme`, `scene`, `overlay`, `integration`,
`timer`, `voice`, `ai-tool`, `automation`, `other`; default from the capabilities), `categories`, `keywords`,
`screenshots` (files in the package, or https addresses in a registry entry), `sourceUrl` and `minAppVersion` (the
lowest fpv-race-pits it runs on; `minHostVersion` still works). A registry entry (registry.json `schemaVersion` 2,
built by the public plugins repository) adds `permissionsText` (what it asks for, in plain words — shown before
install), `adds` (what it adds, for its card), `runtime`, `icon`, `homepage`, `readmeUrl`, `whatsNew` (for the update
card) and `downloads`/`publishedAt`/`updatedAt`; the file's top level lists `types`, `categories` and `removed`
(plugins taken out, and why). Entries too new for the app (`minAppVersion`, `protocol`) aren't offered.

- `GET /api/v1/plugin-registry?search=&type=&category=&sort=name|popular|new|updated` — every search word must
  appear in the name, description, keywords, author, id, categories or type.
- `GET /api/v1/plugin-registry/{id}` — one entry, with `permissionDetails` in plain words.
- `GET /api/v1/plugin-catalogue` — the catalogue's `types` and `categories` (the app's own types offline), and the
  `removed` plugins this computer still has (the app tells the club why).

A per-platform package without a signature may still be installed by the user, as "Not checked" (never by itself).

**Content only.** A `theme`, `scene` or `overlay` plugin with no `entry` runs no code: no process, permissions,
token or actions. Its `contents: {"skins": ["skins/club.json" or "skins/club.frpskin"], "views":
["views/finals.frpview"]}` are imported when it is turned on (skins into the club's looks, screens into custom
screens) and taken out when it is turned off, updated or removed (one still in use stays). Its
`contributes.sceneSources`/`sceneProfiles` and pages work as for any plugin. Its registry entry lists the same zip
under every platform key with a signature each (or one `any` artifact, signed `plugin:<id> <version> any
sha256:<hex>`).
