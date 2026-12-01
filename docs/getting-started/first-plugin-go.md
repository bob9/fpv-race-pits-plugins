# Your first plugin in Go

Ten minutes to a compiled plugin that counts every pilot's laps and shows the count with one press. Go suits
timers and hardware: one small program per computer, nothing for the club to install. You need Go 1.24+, Python
3.9+ (for the tools) and this repository cloned.

You never commit the program: the registry builds it from your source for Windows, macOS and Linux (Intel and
ARM) when your pull request is merged, and signs each build.

## 1. The folder

Make `plugins/lap-counter/` with three files.

`go.mod` — the `replace` line builds against this repository's SDK, so reviewers and CI use exactly the SDK they see:

```
module github.com/yourname/lap-counter

go 1.24

require github.com/bob9/fpv-race-pits-plugins/sdk/go v0.0.0

replace github.com/bob9/fpv-race-pits-plugins/sdk/go => ../../sdk/go
```

`plugin.json` — the program is always `bin/<name>` (`bin/<name>.exe` on Windows):

```json
{
  "id": "io.github.yourname.lap-counter",
  "name": "Lap counter",
  "version": "1.0.0",
  "type": "automation",
  "description": "Counts every pilot's laps today, and shows the count with one press.",
  "author": "Your club",
  "license": "MIT",
  "categories": ["results"],
  "keywords": ["laps", "count"],
  "protocol": "1.1",
  "entry": { "run": { "default": "bin/lap-counter", "windows": "bin/lap-counter.exe" } },
  "capabilities": ["events"],
  "permissions": [],
  "subscribe": ["race.lap"],
  "actions": [
    { "name": "counts", "title": "Laps today", "description": "Every pilot's laps so far today." }
  ]
}
```

`main.go`:

```go
// Lap counter: counts every pilot's laps today and shows the count with one press.
package main

import (
	"context"
	"encoding/json"
	"log"
	"sync"

	fpvracepits "github.com/bob9/fpv-race-pits-plugins/sdk/go"
)

func main() {
	p := fpvracepits.New()
	var mu sync.Mutex
	laps := map[string]int{} // pilot name → laps today

	p.OnEvent("race.lap", func(ctx context.Context, ev fpvracepits.Event) {
		var d struct {
			Lap struct {
				IsHoleshot bool `json:"isHoleshot"`
			} `json:"lap"`
			Pilot struct {
				Name string `json:"name"`
			} `json:"pilot"`
		}
		if err := json.Unmarshal(ev.Data, &d); err != nil || d.Lap.IsHoleshot {
			return // the pass that starts lap 1 isn't a lap
		}
		mu.Lock()
		laps[d.Pilot.Name]++
		n := laps[d.Pilot.Name]
		mu.Unlock()
		p.Logf(fpvracepits.LevelInfo, "%s: %d laps today", d.Pilot.Name, n)
	})

	p.Handle("action.counts", func(ctx context.Context, _ json.RawMessage) (any, error) {
		mu.Lock()
		defer mu.Unlock()
		out := map[string]int{}
		for k, v := range laps {
			out[k] = v
		}
		return out, nil
	})

	if err := p.Run(); err != nil {
		log.Fatal(err)
	}
}
```

Add a `README.md` (what it does, its settings, its permissions and why) and a line for your folder in
`.github/CODEOWNERS` (`/plugins/lap-counter/ @yourname @bob9`).

## 2. Run it without the app

```sh
python3 scripts/devhost.py plugins/lap-counter --race --action counts
```

The stand-in app builds it (`go build`) into a temporary folder, plays it a pretend heat and presses the button:
`{"Blade":3,"Mosquito":3,"Turbo":3,"Zippy":3}`.

## 3. Check it

```sh
python3 scripts/validate.py plugins/lap-counter --smoke --package
```

`--package` builds the package for this computer, as CI will for every platform.

## 4. Try it in fpv-race-pits

Build it where the app expects it, then load the folder:

```sh
cd plugins/lap-counter && go build -o bin/lap-counter . && cd -
```

**Settings → Plugins → Developer mode → Load a folder** → `plugins/lap-counter`. (`bin/` is ignored by git.)

## Good to know

- Timers: `p.ServeTimer(info, yourTimer)` routes the `timer.*` requests; see `sdk/go/examples/fake-timer` and
  [the timer guide](../guides/timer.md).
- The SDK has the 1.2 helpers too: KV storage, the REST API with the plugin's own token, health and sync reports
  ([Go SDK reference](../reference/sdk-go.md), `sdk/go/examples/sync-demo`).
- Only the standard library and this SDK are available offline in CI; other modules need a `go.sum` and are
  fetched when it builds — keep them few, reviewers read them.
