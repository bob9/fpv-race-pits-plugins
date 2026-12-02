# fpv-race-pits plugin docs

A **plugin** adds something to [fpv-race-pits](https://fpv-race-pits.com), the FPV race-day app: a new look, stream
screens, a timer, a link to your club's website, a caller voice, tools for AI agents, or something that happens by
itself when racing does. Each plugin lives in its own GitHub repository, and this registry lists it; once it's
listed, every club sees it in **Settings → Plugins → Browse plugins** and installs it with one press.

New here? Make one in five minutes: **[Getting started](getting-started/README.md)**.

## I want to…

| I want to… | Type | Code? | Start with |
| --- | --- | --- | --- |
| give the app, stream and big screen a new look | `theme` | no | [Make a theme](guides/theme.md) |
| share stream or big-screen screens | `scene` | no | [Make a scene pack](guides/scene.md) |
| show something live on the stream, a panel or a page | `overlay` | usually | [Make an overlay](guides/overlay.md) |
| connect another system: a club website, a chat, an event platform | `integration` | yes | [Make an integration](guides/integration.md) |
| connect lap-timing hardware | `timer` | yes | [Make a timer](guides/timer.md) |
| give the race caller a new voice | `voice` | yes | [Make a voice](guides/voice.md) |
| let AI agents ask or do something new | `ai-tool` | yes | [Make an AI tool](guides/ai-tool.md) |
| do something by itself when a lap, a result or a webhook arrives | `automation` | yes | [Make an automation](guides/automation.md) |
| build it with Claude, ChatGPT or Gemini | any | — | [Build with AI](build-with-ai.md) |

## The docs

**Getting started** — your first plugin in five minutes
- [Choose a path](getting-started/README.md) · [JavaScript](getting-started/first-plugin-js.md) ·
  [Python](getting-started/first-plugin-python.md) · [Go](getting-started/first-plugin-go.md) ·
  [A theme, no code](getting-started/first-theme.md)

**Concepts** — how plugins work
- [Plugin types and their formats](concepts/plugin-types.md)
- [How a plugin runs](concepts/how-plugins-run.md): processes, the lifecycle, content-only plugins
- [Permissions and trust](concepts/permissions.md): what a plugin may do, what the club approves
- [Events](concepts/events.md): the race as it happens (`race.lap`, `race.result` …)
- [Settings](concepts/settings.md): the form the app draws for you
- [Panels and pages](concepts/ui-panels-and-pages.md): your own screens, sandboxed
- [Scenes, screens and themes](concepts/scenes-and-themes.md)
- [Actions and AI tools](concepts/actions-and-ai-tools.md)
- [Storage and the REST API](concepts/storage-and-api.md): files, KV, the plugin's own API token

**Guides** — one per type: [theme](guides/theme.md) · [scene](guides/scene.md) · [overlay](guides/overlay.md) ·
[integration](guides/integration.md) · [timer](guides/timer.md) · [voice](guides/voice.md) ·
[AI tool](guides/ai-tool.md) · [automation](guides/automation.md)

**Reference**
- [plugin.json](reference/manifest.md), field by field ([JSON Schema](plugin.schema.json))
- [The protocol](PROTOCOL.md) (JSON-RPC between the app and a plugin)
- SDKs: [JavaScript](reference/sdk-js.md) · [Python](reference/sdk-python.md) · [Go](reference/sdk-go.md)
- [registry.json](reference/registry.md) (what the app reads)
- [The tools](reference/tools.md): `validate.py`, `devhost.py`, `new-plugin.py` and the rest

**Ship it**
- [Testing](testing.md): without the app, in the app's developer mode, with an AI agent
- [Publishing](publishing.md): your own repository, a release, the one-line pull request, updates
- [Review checklist](review-checklist.md) · [Security model](security.md)
- [Using plugins](using-plugins.md) (for race directors) · [For maintainers](maintainers.md)

**For AI agents:** [AGENTS.md](../AGENTS.md) (the step-by-step), [llms.txt](../llms.txt) (an index of these docs) and
[llms-full.txt](../llms-full.txt) (all of them in one file).
