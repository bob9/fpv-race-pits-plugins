# Your first plugin in Go

Ten minutes to a compiled plugin that counts every pilot's laps and shows the count with one press. Go suits
timers and hardware: one small program per computer, nothing for the club to install. You need Go 1.24+, Python
3.9+ (for the tools) and this repository cloned.

You never commit the program: the registry builds it from your release's source for Windows, macOS and Linux
(Intel and ARM), and signs each build.

## 1. The folder

Your plugin is its own repository. From your clone of this repository, make a `lap-counter` folder next to it;
everything else on this page runs in that folder:

```sh
mkdir ../lap-counter && cd ../lap-counter && git init
```

Then add two files.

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

Now `go.mod`, with the SDK as a module (the one in this repository, `github.com/bob9/fpv-race-pits-plugins/sdk/go`):

```sh
go mod init github.com/yourname/lap-counter
go mod edit -go=1.24
go get github.com/bob9/fpv-race-pits-plugins/sdk/go@main
go mod tidy
```

The registry builds with Go 1.24, so keep `go 1.24` in `go.mod`. `go get` writes the SDK's version into `go.mod` and
its checksums into `go.sum`: commit both. (`@main` is the SDK as it is on GitHub now; run it again to move to a
newer one.)

Add a `README.md` (what it does, its settings, its permissions and why), a `LICENSE` (the MIT text with your name),
and a `.gitignore` with `bin/`.

## 2. Run it without the app

```sh
python3 ../fpv-race-pits-plugins/scripts/devhost.py . --race --action counts
```

The stand-in app builds it (`go build`) into a temporary folder, plays it a pretend heat and presses the button:
`{"Blade":3,"Mosquito":3,"Turbo":3,"Zippy":3}`.

## 3. Check it

```sh
python3 ../fpv-race-pits-plugins/scripts/validate.py . --standalone --smoke --package
```

`--package` builds the package for this computer, as the registry will for every platform.

## 4. Try it in fpv-race-pits

Build it where the app expects it, then load the folder:

```sh
go build -o bin/lap-counter .
```

**Settings → Plugins → Developer mode → Load a folder** → your `lap-counter` folder.

## 5. Publish it

Push it to a public GitHub repository, publish a release tagged `v1.0.0`, and open a pull request here that adds
`"yourname/lap-counter"` to `plugins.json` ([publishing](../publishing.md)). To check it on every push, copy
`.github/workflows/check.yml` from [publishing](../publishing.md#checking-it-in-your-own-repository), with
`actions/setup-go` (`go-version: "1.24"`) in place of `actions/setup-node`.

## Good to know

- Timers: `p.ServeTimer(info, yourTimer)` routes the `timer.*` requests; see `sdk/go/examples/fake-timer` and
  [the timer guide](../guides/timer.md).
- The SDK has the 1.2 helpers too: KV storage, the REST API with the plugin's own token, health and sync reports
  ([Go SDK reference](../reference/sdk-go.md), `sdk/go/examples/sync-demo`).
- Other modules are fetched when it builds, like the SDK: list them in `go.mod` and `go.sum` — keep them few,
  reviewers read them.
