// fake-timer is a timer plugin that invents gate passes: once detection
// starts, every seat with a frequency gets a pass every minLap..maxLap seconds.
// It shows the whole timer capability: connect, frequencies, start/end
// detection, detections and status.
//
// Build:  go build -o bin/fake-timer .
package main

import (
	"context"
	"log"
	"math/rand/v2"
	"sync"
	"time"

	fpvracepits "github.com/bob9/fpv-race-pits-plugins/sdk/go"
)

type settings struct {
	MinLapSeconds float64 `json:"minLapSeconds"`
	MaxLapSeconds float64 `json:"maxLapSeconds"`
}

type fakeTimer struct {
	p      *fpvracepits.Plugin
	mu     sync.Mutex
	freqs  []fpvracepits.Frequency
	cancel context.CancelFunc
	wg     sync.WaitGroup
}

func (t *fakeTimer) Connect(ctx context.Context, in fpvracepits.TimerConnectParams) error {
	go t.p.TimerStatus(context.Background(), fpvracepits.TimerStatus{Connected: true, State: "idle"})
	return nil
}

func (t *fakeTimer) Disconnect(ctx context.Context) error {
	_ = t.EndDetection(ctx)
	go t.p.TimerStatus(context.Background(), fpvracepits.TimerStatus{Connected: false})
	return nil
}

func (t *fakeTimer) SetFrequencies(ctx context.Context, fs []fpvracepits.Frequency) error {
	t.mu.Lock()
	t.freqs = append([]fpvracepits.Frequency(nil), fs...)
	t.mu.Unlock()
	return nil
}

func (t *fakeTimer) StartDetection(ctx context.Context, in fpvracepits.StartDetectionParams) error {
	_ = t.EndDetection(ctx)
	var s settings
	_ = t.p.Settings(&s)
	if s.MinLapSeconds <= 0 {
		s.MinLapSeconds = 0.05
	}
	if s.MaxLapSeconds < s.MinLapSeconds {
		s.MaxLapSeconds = s.MinLapSeconds
	}
	t.mu.Lock()
	freqs := t.freqs
	if len(freqs) == 0 { // nothing configured: pretend there is one seat
		freqs = []fpvracepits.Frequency{{Seat: 0, FrequencyMHz: 5658}}
	}
	run, cancel := context.WithCancel(context.Background())
	t.cancel = cancel
	t.mu.Unlock()
	for _, f := range freqs {
		t.wg.Add(1)
		go func(f fpvracepits.Frequency) {
			defer t.wg.Done()
			for {
				d := s.MinLapSeconds + rand.Float64()*(s.MaxLapSeconds-s.MinLapSeconds)
				select {
				case <-run.Done():
					return
				case <-t.p.Done():
					return
				case <-time.After(time.Duration(d * float64(time.Second))):
				}
				err := t.p.Detection(run, fpvracepits.Detection{
					Seat: f.Seat, FrequencyMHz: f.FrequencyMHz, PilotID: f.PilotID,
					Peak: 180 + rand.IntN(60),
				})
				if err != nil && run.Err() == nil {
					t.p.Logf(fpvracepits.LevelWarn, "detection: %v", err)
				}
			}
		}(f)
	}
	go t.p.TimerStatus(context.Background(), fpvracepits.TimerStatus{Connected: true, State: "detecting"})
	return nil
}

func (t *fakeTimer) EndDetection(ctx context.Context) error {
	t.mu.Lock()
	cancel := t.cancel
	t.cancel = nil
	t.mu.Unlock()
	if cancel != nil {
		cancel()
		t.wg.Wait()
		go t.p.TimerStatus(context.Background(), fpvracepits.TimerStatus{Connected: true, State: "idle"})
	}
	return nil
}

func main() {
	p := fpvracepits.New()
	p.ServeTimer(fpvracepits.TimerInfo{Name: "Fake timer", MaxChannels: 8, Features: []string{"frequencies"}}, &fakeTimer{p: p})
	if err := p.Run(); err != nil {
		log.Fatal(err)
	}
}
