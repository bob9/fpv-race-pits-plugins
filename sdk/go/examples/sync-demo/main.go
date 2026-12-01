// sync-demo shows protocol 1.2: a plugin that is a REST client with its own
// scoped token, keeps its state in plugin storage (KV), reports its sync and
// health, signs in through this computer's browser (auth.loopback), tells the
// app's screens it is linked (ui.setState), sends results only to the
// destinations the race director picked, and waits while offline mode is on.
//
// Build:  go build -o bin/sync-demo .   (bin/sync-demo.exe on Windows)
package main

import (
	"context"
	"encoding/json"
	"errors"
	"log"
	"time"

	fpvracepits "github.com/bob9/fpv-race-pits-plugins/sdk/go"
	"github.com/bob9/fpv-race-pits-plugins/sdk/go/protocol"
	"github.com/bob9/fpv-race-pits-plugins/sdk/go/rpc"
)

func main() {
	p := fpvracepits.New()
	p.Provide(protocol.CapPlatform, nil)
	p.Provide(protocol.CapEventSync, nil)

	// probe reads the events (scope "read") and tries an admin route the
	// token may not use.
	probe := func(ctx context.Context) map[string]any {
		out := map[string]any{"scopes": p.API().Scopes()}
		var events struct {
			Items []json.RawMessage `json:"items"`
		}
		err := p.API().Get(ctx, "/events", &events)
		out["eventsStatus"], out["events"] = status(err), len(events.Items)
		out["forbiddenStatus"] = status(p.API().Get(ctx, "/auth/tokens", nil))
		return out
	}

	p.OnReady(func(ctx context.Context) {
		// Plugin storage survives restarts and is in the app's backups.
		var runs int
		v, err := p.KVGet(ctx, "state", "runs", &runs)
		if err != nil && !errors.Is(err, fpvracepits.ErrNotFound) {
			p.Logf(fpvracepits.LevelWarn, "kv: %v", err)
		}
		runs++
		if _, err := p.KVPut(ctx, "state", "runs", runs, fpvracepits.IfVersion(v)); err != nil {
			p.Logf(fpvracepits.LevelWarn, "kv: %v", err)
		}
		res := probe(ctx)
		res["runs"] = runs
		_ = p.Publish(ctx, p.Topic("probe"), res)

		now := time.Now().UTC()
		_ = p.ReportSync(ctx, fpvracepits.SyncReport{Name: "Sync demo", Connected: true, State: "synced", LastSyncAt: &now,
			Summary: "Everything sent", Destinations: []protocol.DestinationState{{ID: "demo", Label: "Demo results site", Connected: true}}})
		_ = p.ReportHealth(ctx, fpvracepits.HealthItem{Key: "link", Name: "Demo results site", State: protocol.HealthOK, Detail: "Connected"})
		_ = p.SetUIState(ctx, map[string]any{"linked": true})
	})

	p.Handle("action.probe", func(ctx context.Context, _ json.RawMessage) (any, error) { return probe(ctx), nil })

	// connect starts a sign-in whose browser comes back to this computer.
	p.Handle("action.connect", func(ctx context.Context, params json.RawMessage) (any, error) {
		port := 0
		if c := fpvracepits.CallerOf(params); c != nil {
			port = c.Port
		}
		return p.AuthLoopback(ctx, "Sync demo", port)
	})
	p.OnAuthCallback(func(ctx context.Context, cb protocol.AuthCallbackParams) (protocol.AuthCallbackResult, error) {
		if cb.Code == "" {
			return protocol.AuthCallbackResult{OK: false, Message: "The sign-in was cancelled."}, nil
		}
		if _, err := p.KVPut(ctx, "link", "code", cb.Code); err != nil {
			return protocol.AuthCallbackResult{}, err
		}
		_ = p.SetUIState(ctx, map[string]any{"linked": true})
		return protocol.AuthCallbackResult{OK: true, Message: "Linked", To: "/settings/plugins"}, nil
	})

	// kv exposes plugin storage to the plugin's own pages (a hidden action).
	p.Handle("action.kv", func(ctx context.Context, params json.RawMessage) (any, error) {
		var a struct {
			Op         string          `json:"op"`
			Collection string          `json:"collection"`
			ID         string          `json:"id"`
			EventID    string          `json:"eventId"`
			Data       json.RawMessage `json:"data"`
		}
		if err := json.Unmarshal(params, &a); err != nil {
			return nil, rpc.Errorf(rpc.CodeInvalidParams, "%v", err)
		}
		var opts []fpvracepits.KVOption
		if a.EventID != "" {
			opts = append(opts, fpvracepits.ForEvent(a.EventID))
		}
		switch a.Op {
		case "put":
			v, err := p.KVPut(ctx, a.Collection, a.ID, a.Data, opts...)
			return map[string]any{"version": v}, err
		case "get":
			var data json.RawMessage
			v, err := p.KVGet(ctx, a.Collection, a.ID, &data, opts...)
			if errors.Is(err, fpvracepits.ErrNotFound) {
				return map[string]any{"found": false}, nil
			}
			return map[string]any{"found": err == nil, "version": v, "data": data}, err
		case "list":
			docs, err := p.KVList(ctx, a.Collection, opts...)
			return map[string]any{"count": len(docs)}, err
		}
		return nil, rpc.Errorf(rpc.CodeInvalidParams, "op must be put, get or list")
	})

	// The platform list (GET /platforms) shows it.
	p.Handle(protocol.MethodPlatformStatus, func(ctx context.Context, _ json.RawMessage) (any, error) {
		return protocol.Platform{ID: "sync-demo", Name: "Sync demo", Linked: true,
			Status: protocol.PlatformStatus{State: "linked", Summary: "Everything sent"}}, nil
	})

	// Results go only to the destinations chosen for the event.
	p.Handle(protocol.MethodSyncPush, func(ctx context.Context, params json.RawMessage) (any, error) {
		var sp protocol.SyncEventParams
		_ = json.Unmarshal(params, &sp)
		if p.Offline() {
			return map[string]any{"queued": true}, nil
		}
		_ = p.Publish(ctx, p.Topic("pushed"), map[string]any{"eventId": sp.EventID, "destinations": sp.Destinations})
		return map[string]any{"sent": sp.Destinations}, nil
	})
	p.Handle(protocol.MethodSyncListEvents, func(ctx context.Context, _ json.RawMessage) (any, error) {
		return protocol.SyncListResult{Events: []protocol.SyncRemoteEvent{}}, nil
	})
	p.Handle(protocol.MethodSyncStatus, func(ctx context.Context, params json.RawMessage) (any, error) {
		var sp protocol.SyncEventParams
		_ = json.Unmarshal(params, &sp)
		return protocol.SyncState{EventID: sp.EventID, Incoming: []protocol.SyncChange{}, Outgoing: []protocol.SyncChange{}, Summary: "Not linked"}, nil
	})

	p.OnResume(func(ctx context.Context) {
		_ = p.Publish(ctx, p.Topic("resumed"), map[string]any{"at": time.Now().UTC()})
	})
	p.OnAdopted(func(ctx context.Context, a protocol.AdoptedParams) {
		_ = p.Publish(ctx, p.Topic("adopted"), a)
	})

	if err := p.Run(); err != nil {
		log.Fatal(err)
	}
}

// status is the HTTP status of a REST call's outcome (200 = fine).
func status(err error) int {
	var ae *fpvracepits.APIError
	switch {
	case err == nil:
		return 200
	case errors.As(err, &ae):
		return ae.Status
	case errors.Is(err, fpvracepits.ErrNoAPI):
		return -1
	}
	return 0
}
