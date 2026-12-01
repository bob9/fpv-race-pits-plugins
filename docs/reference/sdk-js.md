# JavaScript SDK (Node.js)

[`sdk/js/fpvracepits.mjs`](../../sdk/js/fpvracepits.mjs): one file, no dependencies, Node.js 18+. Copy it next to
your `main.mjs` (`scripts/new-plugin.py` does). It speaks protocol 1.2 and works with apps that speak 1.0 or 1.1.

```js
import { Plugin, RPCError, ErrorCodes } from "./fpvracepits.mjs";

const p = new Plugin();
p.onEvent("race.lap", async (ev) => { /* ev = {seq, time, topic, data} */ });
p.handle("action.hello", async (params) => ({ said: "hello" }));
p.onReady(async () => p.log("info", "ready"));
p.run();
```

`console.log` and `process.stdout.write` are redirected to stderr (the plugin's log) once `run()` starts, so they
can't break the protocol. Events and notifications are handled one at a time, in order (async handlers are awaited);
requests from the app run at the same time.

## Registering

| Method | |
| --- | --- |
| `onEvent(pattern, fn)` | handle a bus topic (`"race.lap"`, `"race.*"`); also subscribes and declares `events` |
| `handle(method, fn)` | serve a request: `"action.<name>"`, `"webhook.<id>"`, `"tts.synthesize"`, `"scenes.variables"`, `"sync.*"` … `fn(params)` returns the answer (any JSON) or throws |
| `provide(capability, details)` | report a capability in `initialize` (required for `timer`, `voice`, `ai`, `race-format`, `video-processor`) |
| `onInit(fn)` | during `initialize` (before calls are allowed) |
| `onReady(fn)` | after `initialized`: start working, calls allowed |
| `onSettingsChanged(fn)` | `fn(settings)` when someone saves the form |
| `onShutdown(fn)` | the app is stopping the plugin (exit within 5 s) |
| `serveTimer(info, timer)` | the timer capability: `timer` has `connect(p)`, `disconnect()`, `setFrequencies(list)`, `startDetection(p)`, `endDetection()` |
| `run()` | serve until stdin closes; returns a promise |

## State

| Property | |
| --- | --- |
| `p.init` | the `initialize` params: `p.init.plugin.{id, version, dir, dataDir}`, `p.init.host.{version, os, arch, offline, api}`, `p.init.permissions`, `p.init.locale` |
| `p.settings` | the current settings (defaults applied) |
| `p.offline` | 1.2: offline mode is on |

## Calling the app

| Method | Needs | |
| --- | --- | --- |
| `log(level, message, fields?)` | — | `debug`, `info`, `warn`, `error` |
| `publish(topic, data)` | — | `p.topic(name)` = `plugin.<id>.<name>` (always allowed) |
| `subscribe(...patterns)` | — | more topics at run time |
| `setSettings(values)` | — | merge into its settings (validated) |
| `notifyUser(message, {level, title, link})` | `notifications` | a toast; `level` `info`, `success`, `warning`, `error` |
| `publishFeed(feed, data)` | a feed in `contributes.feeds` | ≤ 256 KB |
| `fetch(url, {method, headers, body, timeoutMs})` | `network` + `networkHosts` | → `{status, headers, body}` (or `bodyBase64`); an object `body` is sent as JSON |
| `store(op, params)` | `store.read` | `listEvents`, `getEvent`, `listPilots`, `getPilot`, `listClubs`, `listStages`, `listRounds`, `listRaces`, `getRace`, `listResults` |
| `registerPanel(panel)` | `ui` | a panel at run time |
| `detection({seat, frequencyMHz, peak, time})`, `timerStatus(status)` | `timer` | |
| `call(method, params, {timeoutMs})`, `notify(method, params)` | | anything else in [PROTOCOL.md](../PROTOCOL.md) |

## Protocol 1.2

| Method | |
| --- | --- |
| `api(method, path, body)` | the REST API with the plugin's own token (`apiScopes`); refreshes on a 401; throws an Error with `.status` and `.problem` |
| `refreshApi()` | a new token |
| `kvGet(collection, id, {eventId})` | → `{collection, id, eventId, version, updatedAt, data}` |
| `kvPut(collection, id, data, {eventId, version})` | → `{version}`; `version: 0` = must not exist, `n` = must still be `n` |
| `kvDelete(collection, id, {eventId, version})` | |
| `kvList(collection, {eventId})` | every document (pages followed for you) |
| `reportSync(report)` | `{name, connected, waiting, lastSyncAt, state, summary, destinations}` |
| `reportHealth(items)` | `[{key, name, state: ok\|warn\|error\|off, detail, href}]` |
| `authLoopback(label, port)` | start a browser sign-in → `{callbackUrl, state, expiresAt}`; `port` from the action's `_caller.port` |
| `onAuthCallback(fn)` | the browser came back: `fn({state, code, query, _caller})` → `{ok, message, to}` |
| `setUIState(values)` | values `contributes.slots`/`commands` `when` conditions read |
| `destinations(eventId)` | where the event's results go |
| `onResume(fn)` | offline mode went off |
| `onAdopted(fn)` | the one-time data handover finished |

## Errors

Throw `new RPCError(ErrorCodes.InvalidParams, "give the pilot's name")` for a specific code, or any `Error` (sent as
`-32603`). Calls to the app reject with `RPCError` (`.code`, `.rpcMessage`, `.data`): `-32000` permission denied,
`-32001` not supported, `-32004` not found, `-32006` unavailable (offline, not reachable), `-32009` invalid state
(a KV version conflict), `-32003` timed out.
