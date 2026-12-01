# fpv-race-pits plugins

The plugin registry for [fpv-race-pits](https://fpv-race-pits.com), the FPV race-day app: timing, heats, the race
screen, the stream and the club website. Plugins add what a club needs that the app doesn't do yet — a new look,
stream screens, another timer, a Discord bot, a link to a national body, tools for AI agents.

**Anyone can add one.** Send a pull request with your plugin's folder; a bot checks it and shows how it will look;
a maintainer reviews it; when it's merged, it appears in every fpv-race-pits under **Settings → Plugins → Browse
plugins**. Plugins only do what the club allows, and themes and scene packs run no code at all.

## Make a plugin

| | |
| --- | --- |
| **Five minutes** | [Getting started](docs/getting-started/README.md): a theme with no code, or a first plugin in JavaScript, Python or Go |
| **By type** | [theme](docs/guides/theme.md) · [scene pack](docs/guides/scene.md) · [overlay](docs/guides/overlay.md) · [integration](docs/guides/integration.md) · [timer](docs/guides/timer.md) · [voice](docs/guides/voice.md) · [AI tool](docs/guides/ai-tool.md) · [automation](docs/guides/automation.md) |
| **With AI** | [Build with AI](docs/build-with-ai.md) — Claude, ChatGPT, Gemini; agents start at [AGENTS.md](AGENTS.md) |
| **Everything** | [the docs](docs/README.md) · [plugin.json](docs/reference/manifest.md) · [protocol](docs/PROTOCOL.md) · SDKs for [JavaScript](docs/reference/sdk-js.md), [Python](docs/reference/sdk-python.md), [Go](docs/reference/sdk-go.md) |

```sh
python3 scripts/new-plugin.py --type overlay --id com.yourclub.lap-board --name "Lap board" --github you   # from a template
python3 scripts/devhost.py plugins/lap-board --race                                                       # run it, no app needed
python3 scripts/validate.py plugins/lap-board --smoke --run-tests                                        # the check CI runs
```

Then [open a pull request](docs/publishing.md). Nothing to install: the tools are plain Python 3.

## Plugin types

| Type | Is | Code |
| --- | --- | --- |
| `theme` | a new look for every screen | none |
| `scene` | stream and big-screen screens | usually none |
| `overlay` | live panels, pages, data feeds, OBS overlays | usually |
| `integration` | a link to another system | yes |
| `timer` | lap-timing hardware | yes |
| `voice` | a caller voice | yes |
| `ai-tool` | tools for AI agents | yes |
| `automation` | does something when racing happens | yes |

Each has a template in [`templates/`](templates) and a format: [plugin types](docs/concepts/plugin-types.md).

## In the registry

<!-- registry:start -->
| Plugin | Type | What it does |
| --- | --- | --- |
| [**Carbon**](plugins/carbon-theme) | Theme | A carbon-fibre look for race night: graphite panels, a signal-orange accent and crisp white numbers on the stream and the big screen. |
| [**Finals screens**](plugins/finals-screens) | Scene pack | Three stream screens for finals night: the race over the pilot cameras, the bracket between heats, and the podium. |
| [**Lap ticker**](plugins/lap-ticker) | Overlay or widget | A live feed of every lap with personal bests picked out. A small example of a plugin that adds its own panel. |
| [**Race log (CSV)**](plugins/race-log) | Automation | Writes every lap to a spreadsheet-friendly CSV file in the plugin's data folder. A small Python example. |
| [**Race stats for AI agents**](plugins/race-stats) | AI tool | Gives AI agents tools to answer questions about today's racing: the fastest laps, one pilot's day, and who flies the most consistent laps. |
<!-- registry:end -->

Browse them with search and filters at [docs/browse](docs/browse/index.html) (on GitHub Pages), or in the app.

## How it works

- [`plugins/`](plugins) — every plugin's source, one folder each, owned by its authors ([CODEOWNERS](.github/CODEOWNERS)).
- [`registry.json`](registry.json) and [`packages/`](packages) — built and signed when a pull request is merged;
  fpv-race-pits reads `registry.json` ([format](docs/reference/registry.md)).
- [`categories.json`](categories.json), [`removed.json`](removed.json) — the categories Browse filters by, and
  plugins taken out.
- [`scripts/`](scripts) — the tools ([reference](docs/reference/tools.md)); [`sdk/`](sdk) — the SDKs.
- [Security model](docs/security.md) · [Review checklist](docs/review-checklist.md) · [Contributing](CONTRIBUTING.md)

## Licence

[MIT](LICENSE), unless a plugin's own folder says otherwise.
