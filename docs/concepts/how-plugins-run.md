# How a plugin runs

## Its own program

A plugin with code is its own program — Node.js, Python, Go, anything — that fpv-race-pits starts and talks to with
JSON-RPC 2.0, one JSON message per line on stdin and stdout. If it crashes, race control carries on: the app restarts
it with back-off (1 s, doubling to 60 s) and, after 8 quick failures, marks it **failed** until someone presses
**Restart**. The SDKs ([JavaScript](../reference/sdk-js.md), [Python](../reference/sdk-python.md),
[Go](../reference/sdk-go.md)) do all of the wiring; you write handlers.

**stdout belongs to the protocol.** Anything else printed there breaks it. Log with `p.log(...)`; the SDKs send
`console.log`/`print()` to stderr, which the app shows in the plugin's **Logs**.

Two other ways a plugin can run:

- **WebSocket** (`"transport": "websocket"`): a program elsewhere on the network connects to
  `ws://<fpv-race-pits>/api/plugin/ws` with the token shown when the plugin is turned on. Good for a Raspberry Pi at
  the gate. The registry package then only carries its manifest and pages.
- **Content only** (a theme, scene or overlay with no `entry`): nothing runs; the app imports its files
  ([plugin types](plugin-types.md)).

## The lifecycle

```
app                                   plugin
 │── initialize {protocolVersion, host, plugin, permissions, settings, locale} ──▶│
 │◀── {protocolVersion, capabilities, subscribe} ─────────────────────────────────│
 │── initialized ────────────────────────────────────────────────────────────────▶│  start working now
 │── event {seq, time, topic, data} … (what it subscribed to) ───────────────────▶│
 │── action.<name> {params, _caller} ─────────────────────────────────────────────▶│  a button, REST, an AI tool
 │◀── log / bus.publish / ui.notify / net.fetch / store.* / kv.* … ───────────────│
 │── ping (every 15 s; 3 missed = restart) ───────────────────────────────────────▶│
 │── settings.changed {settings} ────────────────────────────────────────────────▶│
 │── shutdown {reason: disable|restart|exit|update} ─────────────────────────────▶│  exit within 5 s
```

- **initialize** tells the plugin who and where it is: `host` (`name`, `version`, `os`, `arch`, `apiUrl`, and in 1.2
  `api`, `offline`, `demo`, `clubLanguage`), `plugin` (`id`, `version`, `dir`, `dataDir`), the `permissions` the club
  granted and its `settings`. It answers its protocol version, the `capabilities` it provides (each must be in
  `plugin.json`; `timer`, `voice`, `ai`, `race-format` and `video-processor` must be reported here with their
  details, or the app won't use them) and extra topics to subscribe to.
- **initialized** means: go. Calls to the app are allowed from here on (`onReady` / `on_ready` / `OnReady`).
- Events arrive **in order, one at a time**. Requests (actions, `timer.*`, `tts.*` …) may run at the same time.
- Requests time out after 30 s unless the protocol says otherwise.

The full message list is in [PROTOCOL.md](../PROTOCOL.md).

## Where it runs

- **Working folder**: the plugin's own folder (`plugin.dir`). Read your files relative to it.
- **Data folder**: `plugin.dataDir` (also `$FRP_DATA_DIR`), a private folder kept across restarts and updates,
  deleted on uninstall. Writing there needs the `files` permission.
- **Environment**: an allow-list — `PATH`, `HOME`, locale, temp folders, proxies, and `FRP_PLUGIN_ID`,
  `FRP_PLUGIN_DIR`, `FRP_DATA_DIR`, `FRP_HOST_VERSION`, `FRP_API_URL`. Never the app's settings or anyone's
  credentials.
- **When**: once the app's web server is up; stopped when the plugin is turned off, the app quits or it's updated.
  On Windows a plugin and anything it starts are one job: they end together.

## Versions

- **Your plugin's version** (`version`, semver) goes up with every release. Apps update only to a newer version;
  one that asks for more permissions waits for the club's approval.
- **The protocol** (`protocol`): `"1"`/`"1.0"`, `"1.1"` or `"1.2"` — the newest your plugin needs. Minors only add
  things, so an older plugin works on a newer app. A `"1.2"` plugin isn't offered to apps that speak only 1.1.
- **The app** (`minAppVersion`): the oldest fpv-race-pits it runs on, when you rely on something newer than the
  protocol says.

## Updates

The app reads the registry when it starts, every 6 hours, and when **Browse plugins** opens. A newer version of an
installed plugin shows **Update**. Signed plugins (everything listed here, once the registry's key is set up)
update by themselves — never while a heat is staged or racing (they wait for the race to end), never when the new
version asks for more than the club allowed, and not at all if the club turned automatic updates off for it.
