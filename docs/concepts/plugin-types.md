# Plugin types and their formats

Every plugin has a `type` in its `plugin.json`. Browse plugins filters by it, the registry checks the plugin has what
its type needs, and each type has a template (`templates/<type>/`) that passes the checks as it is.

| Type | What it is | Code? | Must have | Template | Guide |
| --- | --- | --- | --- | --- | --- |
| `theme` | a skin: colours, fonts, backgrounds, overlay frames for every screen | **never** | `contents.skins` | [theme](../../templates/theme) | [guide](../guides/theme.md) |
| `scene` | stream and big-screen screens, scene sources and profiles | usually not | `contents.views` (or URL `sceneSources`) | [scene](../../templates/scene) | [guide](../guides/scene.md) |
| `overlay` | a live panel, page, data feed or OBS overlay | usually | a panel, page, feed, scene source — or `contents.views` | [overlay](../../templates/overlay) | [guide](../guides/overlay.md) |
| `integration` | a link to another system: a club or national platform, chat, results site, event sync | yes | an entry; usually `network` or `apiScopes` | [integration](../../templates/integration) | [guide](../guides/integration.md) |
| `timer` | lap-timing hardware or a timing service | yes | the `timer` capability | [timer](../../templates/timer) | [guide](../guides/timer.md) |
| `voice` | a text-to-speech voice for the race caller | yes | the `voice` capability | [voice](../../templates/voice) | [guide](../guides/voice.md) |
| `ai-tool` | tools AI agents call through the app's MCP server | yes | `contributes.tools` | [ai-tool](../../templates/ai-tool) | [guide](../guides/ai-tool.md) |
| `automation` | does something by itself when a lap, a result or a webhook arrives | yes | `subscribe` or `contributes.webhooks` | [automation](../../templates/automation) | [guide](../guides/automation.md) |
| `other` | anything else (pick a type above when one fits) | yes | an entry | [other](../../templates/other) | — |

A plugin can do more than its type says — an integration can add a panel, a timer can offer AI tools. The type is
what it's **for**: what people look for in Browse plugins.

## Content plugins: no code runs

A `theme`, `scene` or `overlay` **without an `entry`** is *content only*. fpv-race-pits never starts a program for
it. When the club turns it on, the app imports its `contents` — each skin into **Settings → Skins**, each screen
into **Broadcast → Custom views** — and when they turn it off or remove it, takes them out again (a skin still in
use stays until it isn't). Nothing is applied by itself: the club chooses when to wear a skin or put a screen on air.

A content plugin may not ask for permissions, network hosts or API scopes, and has no actions, settings, bus topics,
panels, tools or webhooks. Its only capability can be `scene-source`, for URL scenes (below). Its folder may hold
only `plugin.json`, its skins (`.json`, `.frpskin`), screens (`.frpview`), pictures, a README, a CHANGELOG and a
licence — no scripts, web pages or SVG. That is what makes it safe to install from anyone.

```json
"contents": {
  "skins": ["skins/sunset.json"],
  "views": ["views/race.frpview", "views/up-next.frpview"]
}
```

## The folder for each type

Every plugin lives in its own GitHub repository, with `plugin.json` at the top (or in a folder that its line in
`plugins.json` names). `new-plugin.py` makes it in a folder named after the last part of its id
(`com.yourclub.lap-board` → `lap-board/`). Every plugin has:

| File | Required | What it is |
| --- | --- | --- |
| `plugin.json` | yes | the manifest ([reference](../reference/manifest.md)) |
| `README.md` | yes | what it does, how to set it up, why it needs each permission |
| `CHANGELOG.md` | recommended | `## 1.2.0` sections, newest first; the newest shows as "What's new" in the app |
| `LICENSE` | when not MIT; recommended for MIT | the licence text (`new-plugin.py` adds MIT with your name) |
| `screenshots/` | themes and scene packs: yes; others: recommended | png, jpg or webp, 1 MB or less each, 16:9 |
| `icon.png` / `icon.svg` | optional | square, 256 KB or less |
| `test/` or `tests/` | recommended for code | run by the registry on every release |

Then, by type:

**theme**
```
skins/<skin>.json        a skin document (or <skin>.frpskin, exported from Settings → Skins)
screenshots/preview.png
```

**scene** (content only)
```
views/<screen>.frpview   screens from Broadcast → Custom views → Share file
screenshots/<screen>.png
```

**overlay** (code)
```
main.mjs                 the plugin (or main.py, or Go)
fpvracepits.mjs          the SDK, copied from sdk/js
ui/index.html            its panel or page, served sandboxed (ui.static)
test/*.test.mjs
```

**integration**, **ai-tool**, **automation**, **other** (code)
```
main.mjs + fpvracepits.mjs + lib.mjs      (Node.js)
main.py + fpvracepits.py                  (Python)
main.go + go.mod                          (Go: built from source by the registry; never commit bin/)
test/ or tests/
```

**timer**, **voice** (code) — as above; the SDK's `serveTimer` / `ServeTimer` helper, or `tts.voices` and
`tts.synthesize` handlers. A timer on USB asks for `serial`.

## How code runs in the registry

The registry runs plugins the same way on every club's computer, so code plugins use one of:

| Runtime | `entry.run` | What the club needs |
| --- | --- | --- |
| Node.js | `{"default": {"command": "node", "args": ["main.mjs"]}}` | Node.js 18+ |
| Python | `{"windows": {"command": "python", "args": ["main.py"]}, "default": {"command": "python3", "args": ["main.py"]}}` | Python 3.9+ |
| Go | `{"default": "bin/<name>", "windows": "bin/<name>.exe"}` + `go.mod` | nothing: the registry builds a program for each computer |

No `npm install` or `pip install` happens on the club's computer: use the language's standard library and the SDK.
If you really need a library, bundle it into one reviewed file (and keep its source in the repository), or use Go.
A compiled file the registry doesn't build from source must be listed in `bundledBinaries` with where it was built
from, and a reviewer checks it.

## URL scenes (scene sources)

A `scene` or `overlay` can also offer scenes that live at an address — `contributes.sceneSources` with URL
templates like `{baseUrl}/overlay/leaderboard?event={eventId}` — plus `contributes.sceneProfiles` that say which
scene to show at each moment (starting soon, the race, results …) for each kind of racing. With the `scene-source`
capability and no entry, that's still content only. A plugin that needs to fill in its own URL variables (its own
website, an event id from another system) answers `scenes.variables` and so has code. See
[scenes, screens and themes](scenes-and-themes.md).
