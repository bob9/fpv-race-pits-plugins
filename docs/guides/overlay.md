# Make an overlay

An overlay shows something live: a panel on the operator screen or the stream, a page in the app, a data feed custom
screens can bind to, or a scene for OBS. Usually it's a little code that listens to the race plus an HTML page.
Examples: [`bob9/fpv-race-pits-plugin-lap-ticker`](https://github.com/bob9/fpv-race-pits-plugin-lap-ticker) (an operator panel) and
[`templates/overlay`](../../templates/overlay) (a stream panel and a feed).

(Only screens made in the designer, no code? That's a [scene pack](scene.md) — or an overlay with
`contents.views`, which works the same way.)

## The folder

```
your-plugin/
  plugin.json
  main.mjs          listens to events, keeps state, publishes it
  lib.mjs           the logic, without I/O, so it can be tested
  fpvracepits.mjs   the SDK (copy of sdk/js/fpvracepits.mjs)
  ui/index.html     the panel: sandboxed HTML
  test/lib.test.mjs
  screenshots/panel.png
  README.md  CHANGELOG.md
```

## plugin.json

```json
{
  "id": "io.github.yourname.last-lap",
  "name": "Last lap",
  "version": "1.0.0",
  "type": "overlay",
  "description": "Shows the heat's last lap — pilot, lap and time, PBs picked out — as a stream panel and a feed.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["screens", "streaming"],
  "keywords": ["overlay", "last lap", "obs"],
  "screenshots": ["screenshots/panel.png"],
  "entry": { "run": { "default": { "command": "node", "args": ["main.mjs"] } } },
  "capabilities": ["events", "ui"],
  "permissions": [],
  "subscribe": ["race.lap", "race.state"],
  "ui": {
    "static": "ui",
    "panels": [{ "id": "last-lap", "title": "Last lap", "path": "index.html", "placement": "overlay", "width": 640, "height": 160 }]
  },
  "actions": [{ "name": "current", "title": "What it shows now" }],
  "contributes": { "feeds": [{ "id": "last-lap", "name": "Last lap" }] }
}
```

## The pattern

1. **Keep state in the plugin**, from events (`race.lap`, `race.state`, `race.result` — [events](../concepts/events.md)).
2. **Publish it** on your own topic, `p.publish(p.topic("last-lap"), state)`, and as a feed for custom screens,
   `p.publishFeed("last-lap", state)`.
3. **The page** asks for a snapshot when it opens (an action), then redraws on every `fpvracepits:event` for your
   topic. It takes the club's colours from `fpvracepits:init` / `fpvracepits:theme`.

The template's [`main.mjs`](../../templates/overlay/main.mjs) and [`ui/index.html`](../../templates/overlay/ui/index.html)
are that pattern in 100 lines; [panels and pages](../concepts/ui-panels-and-pages.md) has every message.

## For OBS

- `"placement": "overlay"` panels are drawn over the stream; keep the page background transparent.
- For a browser source with its own address, add a `contributes.sceneSources` entry with the `scene-source`
  capability ([scenes](../concepts/scenes-and-themes.md)), and slot it into a profile.
- Use the theme's variables (`--text`, `--accent`, `--font-mono` …), big tabular numbers, and respect
  `prefers-reduced-motion`.

## Test

In your plugin's folder:

```sh
node --test test/
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action current
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke --run-tests
```

Open `ui/index.html` straight in a browser to work on the layout (it shows its fallbacks), then load the plugin in
developer mode to see it live. A screenshot of the panel goes in `screenshots/`.
