# Storage and the REST API

## Files: the plugin's own folder

With the `files` permission, a plugin keeps files in its data folder: `initialize.plugin.dataDir` (also
`$FRP_DATA_DIR`). It survives restarts and updates and is deleted when the plugin is uninstalled. Don't write into
the plugin's own folder (it's replaced on update) or anywhere else.

```python
data_dir = p.init["plugin"]["dataDir"]          # Python
```
```js
const dataDir = p.init.plugin.dataDir;          // JavaScript
```

## KV storage (protocol 1.2)

Documents in the app's own database — so they're in the club's backups and move with them. No permission needed.

```js
await p.kvPut("tallies", "today", { laps: 12 });                     // create or replace
const doc = await p.kvGet("tallies", "today");                       // {collection, id, eventId, version, updatedAt, data}
await p.kvPut("tallies", "today", { laps: 13 }, { version: doc.version });   // only if nobody changed it since
const all = await p.kvList("tallies");                               // every document, in id order
await p.kvPut("notes", "heat-3", { text: "…" }, { eventId });       // belongs to an event: deleted with it
```

- Collections `[a-z0-9._-]`, ids `[A-Za-z0-9._:@-]`, up to 8 MB a document and 64 MB a plugin.
- `version`: put with the version you read, and the write fails (`-32009`, with the current version) if someone else
  wrote first. `version: 0` means "must not exist yet".
- KV stays after uninstall until the club removes the plugin's data.
- Set `"protocol": "1.2"` in plugin.json when you use it. Python: `p.kv_get`, `p.kv_put(…, event_id=, version=)`,
  `p.kv_list`, `p.kv_delete`; Go: `p.KVGet`, `p.KVPut`, `p.KVList`, `p.KVDelete`.

## The REST API with the plugin's own token (protocol 1.2)

Everything the app can do is in its REST API (`/api/v1`). A plugin that asks for `apiScopes` gets a token with
exactly those scopes on every start, and the SDKs use it for you:

```json
"protocol": "1.2",
"apiScopes": ["read", "results:write"]
```
```js
const events = await p.api("GET", "/events");                          // JavaScript
const results = await p.api("GET", `/races/${raceId}/results`);       // needs "read"
await p.api("POST", `/races/${raceId}/results/recalculate`);          // needs "results:write"
```

The club allows each scope when they turn the plugin on (as `api:<scope>`); a route outside them answers
`403 insufficient-scope`. The token works from this computer only, is named `plugin:<id>` in **Settings → API & developers**,
is revoked when the plugin stops, and anything it changes shows as made by "plugin *name*". The SDKs refresh it on a
401 (`api.refresh`). Scopes and what they allow: [permissions](permissions.md). The plugin's sandboxed pages can call
the API with the same scopes through `fpvracepits:api`. Python: `p.api(method, path, body)`; Go: `p.API()`.

`store.*` (read-only race data with `store.read`) still works and needs no 1.2.

## Offline mode, health and sync reports (1.2)

- `initialize.host.offline` says the club turned offline mode on; subscribe to `network.mode` to hear it change, and
  handle `netmode.resume` to send what waited. `net.fetch` fails at once while offline.
- `health.report` puts lines on the plugin's card and the race director's system health:
  `p.reportHealth([{ key: "link", name: "Club website", state: "ok", detail: "Last sent 2 min ago" }])`.
- `sync.report` puts a sync plugin's state in the header next to the club website's.

See `sdk/go/examples/sync-demo` for all of 1.2 in one plugin, and [PROTOCOL.md](../PROTOCOL.md) §8.
