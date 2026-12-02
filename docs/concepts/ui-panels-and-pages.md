# Panels and pages

A plugin can show its own screens inside fpv-race-pits: **panels** (a box on the operator screen, the stage, a stream
overlay, a setup screen or a widget) and **pages** (a full page in the app's menu, or a form the app draws for an
action). They're plain HTML from the plugin's own folder, shown **sandboxed**: they can't see the app's sign-in,
cookies, storage or API, and talk to their plugin only through `postMessage`.

## Declaring them

```json
"capabilities": ["events", "ui"],
"ui": {
  "static": "ui",
  "panels": [
    { "id": "ticker", "title": "Lap ticker", "path": "index.html", "placement": "operator", "width": 480, "height": 360, "icon": "stopwatch" }
  ]
},
"contributes": {
  "pages": [
    { "id": "home", "title": "Podium poster", "section": "tools", "path": "page.html" },
    { "id": "quick", "title": "Post now", "action": "post-podium",
      "form": { "type": "object", "properties": { "raceId": { "type": "string", "title": "Race" } } } }
  ]
}
```

- `ui.static` is a folder in the plugin, served (sandboxed) at `/plugins/<id>/`; `path` is relative to it.
- Panel `placement`: `operator`, `stage`, `overlay`, `setup` or `widget`. Panels need the `ui` capability.
- Page `section`: `main`, `tools`, `event` or `settings`. A `path` page is your HTML; an `action` page is a form the
  app draws from `form` that runs that action.
- 1.2 adds `contributes.slots` (buttons, links, status and panels on the app's own screens) and
  `contributes.commands` (entries in ⌘K) — see [PROTOCOL.md](../PROTOCOL.md) §5.

## Talking to the plugin

```js
// in your page
const send = (msg) => parent.postMessage(msg, "*");
window.addEventListener("message", (e) => {
  if (e.source !== parent) return;                 // only the app talks to you
  const m = e.data || {};
  if (m.type === "fpvracepits:init") { /* m.theme: the club's colours as CSS variables */ }
  if (m.type === "fpvracepits:event") { /* m.topic is plugin.<id>.*, m.data what your plugin published */ }
  if (m.type === "fpvracepits:action-result") { /* m.requestId, m.ok, m.result or m.error */ }
});
send({ type: "fpvracepits:ready" });
send({ type: "fpvracepits:action", requestId: "r1", action: "snapshot", params: {} });
```

| Page → app | |
| --- | --- |
| `fpvracepits:ready` | the page is listening |
| `fpvracepits:action` `{requestId, action, params}` | run one of **this plugin's** actions |
| `fpvracepits:resize` `{height}` | inline panels, 160–2000 px |
| 1.2: `fpvracepits:navigate` `{to}`, `toast`, `confirm`, `close`, `copy`, `api` `{requestId, method, path, body}`, `subscribe` `{topics}` | see PROTOCOL.md §7 |

| App → page | |
| --- | --- |
| `fpvracepits:init` `{pluginId, panelId, theme, mode}` (1.2 adds `tokens`, `locale`, `context`, `route`, `user`) | when it opens |
| `fpvracepits:theme` `{theme, mode}` | the club changed its look |
| `fpvracepits:event` `{topic, data, seq}` | the plugin's own `plugin.<id>.*` topics (and, 1.2, what it subscribed to) |
| `fpvracepits:action-result` `{requestId, ok, result \| error}` | an action finished |

The usual pattern: the plugin keeps state and publishes it on `plugin.<id>.<name>`; the page asks for a snapshot
(an action) when it opens, then redraws on every event.
[`bob9/fpv-race-pits-plugin-lap-ticker`](https://github.com/bob9/fpv-race-pits-plugin-lap-ticker) and
`templates/overlay` do exactly this.

## Looking right

Use the theme the app sends (`--bg`, `--surface`, `--raised`, `--text`, `--muted`, `--accent`, `--font-sans`,
`--font-mono`, `--radius-md` …) as CSS variables, with fallbacks so the page also opens on its own. Keep the
background transparent for overlays. Respect `prefers-reduced-motion`.

## What doesn't work in the sandbox

No cookies, `localStorage` or `sessionStorage` (an opaque origin throws), no calls to the app's API (1.2:
`fpvracepits:api` instead), no `window.print`, no other websites' scripts or fonts (the page is served with a strict
Content-Security-Policy: put fonts and images in `ui/`). Test a page by opening it on its own first, then load the
plugin in developer mode.
