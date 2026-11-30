// lap-logger is the smallest useful fpv-race-pits plugin: it subscribes to lap
// events, logs each one, and publishes a running lap count on its own topic
// ("plugin.<id>.laps").
//
// Build:  go build -o bin/lap-logger .   (bin/lap-logger.exe on Windows)
package main

import (
	"context"
	"encoding/json"
	"log"
	"sync/atomic"

	fpvracepits "github.com/bob9/fpv-race-pits-plugins/sdk/go"
)

type settings struct {
	Prefix string `json:"prefix"`
}

func main() {
	p := fpvracepits.New()
	var laps atomic.Int64

	p.OnEvent("race.lap", func(ctx context.Context, ev fpvracepits.Event) {
		var s settings
		_ = p.Settings(&s)
		var lap struct {
			PilotID string `json:"pilotId"`
			Number  int    `json:"number"`
			Length  int64  `json:"length"` // nanoseconds (core.Lap JSON)
		}
		_ = json.Unmarshal(ev.Data, &lap)
		n := laps.Add(1)
		p.Logf(fpvracepits.LevelInfo, "%slap %d by %s (%d total)", s.Prefix, lap.Number, lap.PilotID, n)
		// Publishing from the event callback is fine; it never blocks on
		// event delivery.
		go func() {
			if err := p.Publish(context.Background(), p.Topic("laps"), map[string]any{"count": n, "seq": ev.Seq}); err != nil {
				p.Logf(fpvracepits.LevelWarn, "publish: %v", err)
			}
		}()
	})
	p.OnEvent("race.start", func(ctx context.Context, ev fpvracepits.Event) {
		laps.Store(0)
		p.Log(fpvracepits.LevelInfo, "race started; lap counter reset")
	})

	if err := p.Run(); err != nil {
		log.Fatal(err)
	}
}
