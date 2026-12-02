# Your first plugin in Python

Five minutes to a plugin that counts every pilot's laps and shows the count when you press a button. You need
Python 3.9+ and this repository cloned. No packages to install: the SDK is one file using only the standard
library.

## 1. Start from the template

```sh
python3 scripts/new-plugin.py --type automation --id io.github.yourname.lap-counter --name "Lap counter" \
  --author "Your club" --github yourname
```

The `automation` template is Python. You get `../lap-counter/`, next to this repository, as its own git
repository: `plugin.json`, `main.py`, `fpvracepits.py` (the SDK, [reference](../reference/sdk-python.md)), a
`tally.py` with its `tests/`, a README, a CHANGELOG, a `LICENSE` and the registry's check for GitHub. For this
walk-through, delete `tally.py` and `tests/`. The rest of this page runs in that folder: `cd ../lap-counter`.

## 2. Write it

Replace `main.py` with:

```python
import fpvracepits

p = fpvracepits.Plugin()
laps = {}  # pilot name → laps today


@p.on_event("race.lap")
def on_lap(ev):
    data = ev["data"]
    if data["lap"].get("isHoleshot"):  # the pass that starts lap 1 isn't a lap
        return
    name = (data.get("pilot") or {}).get("name", "Pilot")
    laps[name] = laps.get(name, 0) + 1
    p.log("info", f"{name}: {laps[name]} laps today")


@p.handle("action.counts")
def counts(_params):
    return laps


if __name__ == "__main__":
    p.run()
```

In `plugin.json`, keep `entry` as it is (it runs `python3 main.py`, and `python main.py` on Windows) and set:

```json
  "description": "Counts every pilot's laps today, and shows the count with one press.",
  "categories": ["results"],
  "keywords": ["laps", "count"],
  "permissions": [],
  "subscribe": ["race.lap"],
  "actions": [
    { "name": "counts", "title": "Laps today", "description": "Every pilot's laps so far today." }
  ]
```

and delete its `settings`. (`print()` is fine: the SDK sends it to the plugin's log, never to the app's protocol.)

## 3. Run it without the app

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action counts
```

The stand-in app plays a pretend heat and presses your button; the last line is your answer:
`{"Zippy": 3, "Mosquito": 3, "Blade": 3, "Turbo": 3}`.

## 4. Check it

```sh
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke --run-tests
```

## 5. Try it in fpv-race-pits

**Settings → Plugins → Developer mode** → **Load a folder** → the full path of your `lap-counter` folder. Race a
heat, then press **Laps today**. **Reload** after a change; **Logs** when something's wrong.

## Good to know

- Handlers run one event at a time, in order; requests from the app (actions) each get their own thread, so keep
  shared data behind a `threading.Lock` when both touch it (the automation template shows how).
- Its own folder for files is `p.init["plugin"]["dataDir"]` (ask for the `files` permission).
- Tests: put `test_*.py` in `tests/`; the registry runs `python3 -m unittest discover -s tests` in the plugin
  folder.
- Publish it: push it to a public GitHub repository, publish a release tagged `v1.0.0`, and open a pull request
  that adds it to `plugins.json` ([publishing](../publishing.md)).
