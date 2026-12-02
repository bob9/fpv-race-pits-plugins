# Your first plugin in JavaScript

Five minutes to a plugin that counts every pilot's laps and shows the count when you press a button. You need
Node.js 18+ and Python 3.9+ (for the tools), and this repository cloned.

## 1. Start from the template

```sh
python3 scripts/new-plugin.py --type other --id io.github.yourname.lap-counter --name "Lap counter" \
  --author "Your club" --github yourname
```

You get `../lap-counter/`, next to this repository, as its own git repository:

| File | What it is |
| --- | --- |
| `plugin.json` | the manifest: who it is, what it does, what it may do ([reference](../reference/manifest.md)) |
| `main.mjs` | the code |
| `fpvracepits.mjs` | the SDK, one file, no dependencies ([reference](../reference/sdk-js.md)) |
| `README.md`, `CHANGELOG.md` | what people read in the registry |
| `LICENSE`, `.github/workflows/check.yml` | MIT with your name, and the registry's check on every push to GitHub |

The rest of this page runs in that folder: `cd ../lap-counter`.

## 2. Write it

Replace `main.mjs` with:

```js
import { Plugin } from "./fpvracepits.mjs";

const p = new Plugin();
const laps = new Map(); // pilot name → laps today

p.onEvent("race.lap", async (ev) => {
  const { lap, pilot } = ev.data;
  if (lap.isHoleshot) return;                     // the pass that starts lap 1 isn't a lap
  const name = pilot?.name ?? "Pilot";
  laps.set(name, (laps.get(name) ?? 0) + 1);
  p.log("info", `${name}: ${laps.get(name)} laps today`);
});

p.handle("action.counts", async () => Object.fromEntries(laps));

p.run();
```

Then tell the app what it listens to and the button it offers. In `plugin.json`, set:

```json
  "type": "automation",
  "description": "Counts every pilot's laps today, and shows the count with one press.",
  "categories": ["results"],
  "keywords": ["laps", "count"],
  "subscribe": ["race.lap"],
  "actions": [
    { "name": "counts", "title": "Laps today", "description": "Every pilot's laps so far today." }
  ]
```

and delete its `settings` (this plugin has none). `type` is `automation` because it does something by itself when
racing happens ([types](../concepts/plugin-types.md)).

## 3. Run it without the app

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action counts
```

`devhost.py` is a stand-in for fpv-race-pits: it starts your plugin, plays it a pretend heat (four pilots, three
laps each), presses the button and prints everything your plugin says:

```
→ initialize: ok (protocol 1.2; capabilities events; listens to race.lap)
→ event race.lap (Zippy lap 1 21.43s PB)
  [info] Zippy: 1 laps today
  …
→ action counts {}
  ← { "Zippy": 3, "Mosquito": 3, "Blade": 3, "Turbo": 3 }
```

## 4. Check it

```sh
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke
```

The same check the registry runs on every release. Fix anything under `error:`; `warning:` lines are worth fixing (a
screenshot helps people choose it).

## 5. Try it in fpv-race-pits

1. **Settings → Plugins → Developer mode**: turn it on.
2. **Load a folder**: the full path of your `lap-counter` folder. It appears as **Your development copy**.
3. Run a heat (or a practice with the simulator timer), then press **Laps today** on the plugin.
4. Changed the code? Press **Reload**. Something wrong? Open **Logs**.

## Next

- Make it show up on the stream: [panels and pages](../concepts/ui-panels-and-pages.md), or start again from the
  `overlay` template.
- Let AI agents ask for the counts: add a `contributes.tools` entry ([AI tools](../concepts/actions-and-ai-tools.md)).
- Publish it: push it to a public GitHub repository, publish a release tagged `v1.0.0`, and open a pull request
  that adds it to `plugins.json` ([publishing](../publishing.md)).
