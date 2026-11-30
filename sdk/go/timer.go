package fpvracepits

import (
	"context"
	"encoding/json"
	"time"

	"github.com/bob9/fpv-race-pits-plugins/sdk/go/protocol"
	"github.com/bob9/fpv-race-pits-plugins/sdk/go/rpc"
)

// Timer-related protocol types.
type (
	TimerInfo            = protocol.TimerInfo
	TimerConnectParams   = protocol.TimerConnectParams
	Frequency            = protocol.Frequency
	StartDetectionParams = protocol.StartDetectionParams
	Detection            = protocol.Detection
	TimerStatus          = protocol.TimerStatus
)

// Timer is implemented by timer plugins. Methods are called by the host's
// timing manager; return quickly (do I/O in goroutines) and report passes
// with Plugin.Detection.
type Timer interface {
	Connect(ctx context.Context, p TimerConnectParams) error
	Disconnect(ctx context.Context) error
	SetFrequencies(ctx context.Context, fs []Frequency) error
	StartDetection(ctx context.Context, p StartDetectionParams) error
	EndDetection(ctx context.Context) error
}

// ServeTimer declares the "timer" capability and routes timer.* requests to t.
func (p *Plugin) ServeTimer(info TimerInfo, t Timer) {
	p.Provide(protocol.CapTimer, info)
	decode := func(params json.RawMessage, v any) error {
		if len(params) == 0 {
			return nil
		}
		if err := json.Unmarshal(params, v); err != nil {
			return rpc.Errorf(rpc.CodeInvalidParams, "%v", err)
		}
		return nil
	}
	p.Handle(protocol.MethodTimerConnect, func(ctx context.Context, params json.RawMessage) (any, error) {
		var in TimerConnectParams
		if err := decode(params, &in); err != nil {
			return nil, err
		}
		return struct{}{}, t.Connect(ctx, in)
	})
	p.Handle(protocol.MethodTimerDisconnect, func(ctx context.Context, _ json.RawMessage) (any, error) {
		return struct{}{}, t.Disconnect(ctx)
	})
	p.Handle(protocol.MethodTimerSetFrequencies, func(ctx context.Context, params json.RawMessage) (any, error) {
		var in protocol.SetFrequenciesParams
		if err := decode(params, &in); err != nil {
			return nil, err
		}
		return struct{}{}, t.SetFrequencies(ctx, in.Frequencies)
	})
	p.Handle(protocol.MethodTimerStartDetection, func(ctx context.Context, params json.RawMessage) (any, error) {
		var in StartDetectionParams
		if err := decode(params, &in); err != nil {
			return nil, err
		}
		return struct{}{}, t.StartDetection(ctx, in)
	})
	p.Handle(protocol.MethodTimerEndDetection, func(ctx context.Context, _ json.RawMessage) (any, error) {
		return struct{}{}, t.EndDetection(ctx)
	})
}

// Detection reports a gate pass to the host. A zero Time means "now".
func (p *Plugin) Detection(ctx context.Context, d Detection) error {
	if d.Time.IsZero() {
		d.Time = time.Now()
	}
	return p.Call(ctx, protocol.MethodTimerDetection, d, nil)
}

// TimerStatus reports connection state / RSSI to the host.
func (p *Plugin) TimerStatus(ctx context.Context, s TimerStatus) error {
	return p.Call(ctx, protocol.MethodTimerStatus, s, nil)
}
