# Python SDK

[`sdk/python/fpvracepits.py`](../../sdk/python/fpvracepits.py): one file, standard library only, Python 3.9+. Copy it
next to your `main.py` (`scripts/new-plugin.py` does). It speaks protocol 1.2 and works with apps that speak 1.0 or
1.1.

```python
import fpvracepits

p = fpvracepits.Plugin()

@p.on_event("race.lap")
def on_lap(ev):                      # ev = {"seq", "time", "topic", "data"}
    p.log("info", f"lap {ev['data']['lap']['number']}")

@p.handle("action.hello")
def hello(params):
    return {"said": "hello"}

if __name__ == "__main__":
    p.run()
```

`print()` goes to stderr (the plugin's log); stdout is the protocol's. A reader thread receives messages; events and
notifications run in order on one dispatcher thread; each request from the app (an action, `tts.synthesize` …)
runs on its own thread. Calls to the app block the calling thread until the answer arrives and work from any
handler — guard shared data with a `threading.Lock`.

## Registering (all work as decorators)

| Method | |
| --- | --- |
| `on_event(pattern)` | handle a bus topic (`"race.lap"`, `"race.*"`) |
| `handle(method)` | serve a request: `"action.<name>"`, `"webhook.<id>"`, `"tts.voices"` …; return the answer or raise |
| `provide(capability, details)` | report a capability in `initialize` (required for `timer`, `voice`, `ai`, `race-format`, `video-processor`) |
| `on_init`, `on_ready`, `on_shutdown` | lifecycle (calls to the app are allowed from `on_ready`) |
| `on_settings_changed` | `fn(settings)` |
| `serve_timer(info, timer)` | `timer` has `connect(params)`, `disconnect()`, `set_frequencies(list)`, `start_detection(params)`, `end_detection()` |
| `run()` | serve until the app closes stdin |

## State

`p.init` (the `initialize` params: `p.init["plugin"]["dataDir"]` …), `p.settings` (a dict, defaults applied),
`p.ready` and `p.done` (`threading.Event`s).

## Calling the app

| Method | Needs | |
| --- | --- | --- |
| `log(level, message, **fields)` | — | |
| `publish(topic, data)`, `topic(name)` | — | `plugin.<id>.<name>` is always allowed |
| `subscribe(*patterns)` | — | |
| `set_settings(values)` | — | |
| `notify_user(message, level="info", title=None, link=None)` | `notifications` | |
| `publish_feed(feed, data)` | a declared feed | |
| `fetch(url, method="GET", headers=None, body=None)` | `network` + `networkHosts` | → `{"status", "headers", "body"}` (or `"bodyBase64"`); `body` is a string |
| `call("store.listResults", {"id": event_id})` | `store.read` | the `store.*` methods |
| `register_panel(panel)` | `ui` | |
| `detection(seat, frequency_mhz=0, peak=0, time=None, **extra)`, `timer_status(connected, state="", message="", **extra)` | `timer` | |
| `call(method, params, timeout=30.0)`, `notify(method, params)` | | anything else in [PROTOCOL.md](../PROTOCOL.md) |

## Protocol 1.2

| Method | |
| --- | --- |
| `api(method, path, body=None)` | the REST API with the plugin's own token (`apiScopes`); refreshes on a 401 |
| `refresh_api()` | |
| `kv_get(collection, id, event_id=None)`, `kv_put(collection, id, data, event_id=None, version=None)`, `kv_delete(…)`, `kv_list(collection, event_id=None)` | plugin storage |
| `report_sync(**report)`, `report_health(items)` | |
| `auth_loopback(label, port=0)`, `on_auth_callback` | browser sign-in |
| `set_ui_state(**values)`, `destinations(event_id)` | |
| `on_resume` | offline mode went off |

## Errors

Raise `fpvracepits.RPCError(fpvracepits.INVALID_PARAMS, "give the pilot's name")`, or any exception (sent as
`-32603` with its message). Calls to the app raise `RPCError` (`.code`, `.message`, `.data`); the codes are module
constants: `PERMISSION_DENIED`, `NOT_SUPPORTED`, `NOT_FOUND`, `UNAVAILABLE`, `INVALID_STATE`, `TIMEOUT` ….
