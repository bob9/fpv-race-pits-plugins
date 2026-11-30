# fpv-race-pits plugins

The plugin registry for [fpv-race-pits](https://fpv-race-pits.com), the FPV race-day app: timing, heats, the
race screen, the stream and the club website. Plugins add what a club needs that the app doesn't do yet: another
timer, a Discord bot, a scoreboard, a link to a national body.

fpv-race-pits reads [`registry.json`](registry.json) here. In the app open **Settings → Plugins → Browse**, pick a
plugin and press **Install**. A plugin only does what you allow, and only reaches the websites it lists.

## In the registry

| Plugin | What it does |
|---|---|
| **AUFPV platform** (`au.org.aufpv.platform`) | Built into fpv-race-pits; not installed until you add it. Connect your AUFPV clubs (national and local), pick a club's event and run it with all its pilots, publish results, use AUFPV's stream scenes. |
| **Lap ticker** (`dev.fpvracepits.lap-ticker`) | A live feed of every lap, personal bests picked out. An example of a plugin with its own panel (Node.js). |
| **Race log** (`dev.fpvracepits.race-log`) | Writes every race to a file. An example in Python. |

AUFPV ships inside the app, so it installs without internet; it is listed in the app's own registry, not in
`registry.json`.

## Make a plugin

- **[The plugin guide](docs/README.md)**: what a plugin can do, the manifest, settings, panels, stream scenes,
  sync providers, tools for AI agents. The [protocol](docs/PROTOCOL.md) and the
  [manifest schema](docs/plugin.schema.json) are the reference.
- **SDKs**: [JavaScript (Node.js)](sdk/js/fpvracepits.mjs), [Python](sdk/python/fpvracepits.py) and
  [Go](sdk/go) — each with examples (`sdk/*/examples`).
- **Or ask your AI agent**: fpv-race-pits can make a plugin with you ([how](docs/build-with-ai.md)).

Try a plugin on your own computer first: **Settings → Plugins → Developer mode → Load a folder**.

## Publish your plugin here

1. Fork this repository.
2. Add your plugin's folder under `plugins/<your-plugin>/` with its `plugin.json` (a unique `id` such as
   `com.yourclub.discord-podium`, a [semver](https://semver.org) `version`, and the smallest `permissions` it needs).
3. Run `python3 scripts/build-registry.py`. It packages every plugin into `packages/` and writes `registry.json`
   with each package's sha256.
4. Open a pull request. We check what it asks for before it is merged; plugins checked by the fpv-race-pits team
   are marked **Verified** in the app.

To release a new version, raise `version` in its `plugin.json`, run the script again and open a pull request. Apps
with the plugin installed are told an update is available.

## Licence

[MIT](LICENSE), unless a plugin's own folder says otherwise.
