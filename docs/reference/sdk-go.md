# Go SDK

Module `github.com/bob9/fpv-race-pits-plugins/sdk/go` ([source](../../sdk/go)), standard library only. Packages:
`fpvracepits` (the plugin), `protocol` (every message type, the source of truth for the protocol), `rpc` (JSON-RPC
over a stream) and `framering` (shared-memory video frames for video processors). Examples: `sdk/go/examples/`
(`lap-logger`, `fake-timer`, `sync-demo` for all of 1.2).

Your plugin depends on it like any module. In your plugin's folder:

```sh
go get github.com/bob9/fpv-race-pits-plugins/sdk/go@main
```

That writes the SDK's version (the commit on `main`) into `go.mod`, and its checksums into `go.sum`; commit both, so
the registry builds your release with exactly that SDK. Run it again to move to a newer SDK. Keep `go 1.24` in
`go.mod`: the registry builds with Go 1.24.

```go
p := fpvracepits.New()
p.OnEvent("race.lap", func(ctx context.Context, ev fpvracepits.Event) { /* ev.Data is json.RawMessage */ })
p.Handle("action.hello", func(ctx context.Context, params json.RawMessage) (any, error) {
	return map[string]string{"said": "hello"}, nil
})
p.OnReady(func(ctx context.Context) { p.Log(fpvracepits.LevelInfo, "ready") })
if err := p.Run(); err != nil {
	log.Fatal(err)
}
```

Events are delivered in order, one at a time; requests each get a goroutine. Don't write to stdout — use `p.Log`,
or the standard `log` package (stderr).

## Registering

| Func | |
| --- | --- |
| `New() *Plugin` | |
| `OnEvent(pattern, EventFunc)` | a bus topic pattern |
| `Handle(method, HandlerFunc)` | a request: `action.<name>`, `webhook.<id>`, `tts.synthesize` … |
| `Provide(capability, details)` | report a capability in `initialize` |
| `OnInit`, `OnReady`, `OnShutdown`, `OnSettingsChanged` | lifecycle |
| `ServeTimer(info TimerInfo, t Timer)` | the timer capability (`Connect`, `Disconnect`, `SetFrequencies`, `StartDetection`, `EndDetection`) |
| `Run() error`, `RunStream(rpc.Stream) error` | serve over stdio (or any stream, for tests and WebSocket) |

## State

`Init() *InitializeParams`, `Settings(&v) error` (decode the current settings), `Ready()` and `Done()` (channels),
`Offline() bool` (1.2).

## Calling the app

| Func | Needs |
| --- | --- |
| `Log(level, msg, kv...)`, `Logf(level, format, args...)` | — |
| `Publish(ctx, topic, data)`, `Topic(name)`, `Subscribe(ctx, patterns...)` | — |
| `SetSettings(ctx, values)` | — |
| `NotifyUser(ctx, level, message)` | `notifications` |
| `PublishFeed(ctx, feed, data)` | a declared feed |
| `Fetch(ctx, protocol.FetchParams{URL, Method, Headers, Body, TimeoutMs})` → `protocol.FetchResult` | `network` + `networkHosts` |
| `RegisterPanel(ctx, panel)` | `ui` |
| `Detection(ctx, Detection)`, `TimerStatus(ctx, TimerStatus)` | `timer` |
| `Call(ctx, method, params, &result)`, `Notify(ctx, method, params)` | anything in [PROTOCOL.md](../PROTOCOL.md) (`store.*` with `store.read`) |

## Protocol 1.2

| Func | |
| --- | --- |
| `API() *APIClient` → `Get(ctx, path, &out)`, `Do(ctx, method, path, body, &out)`, `Scopes()`, `Refresh(ctx)` | the REST API with the plugin's own token; `*APIError` on a refusal |
| `KVGet(ctx, coll, id, &v, opts...) (version, error)`, `KVPut(ctx, coll, id, v, opts...) (version, error)`, `KVDelete`, `KVList` | options `ForEvent(eventID)`, `IfVersion(n)` |
| `ReportSync(ctx, SyncReport)`, `ReportHealth(ctx, items...)` | |
| `AuthLoopback(ctx, label, port)`, `OnAuthCallback(fn)` | browser sign-in |
| `SetUIState(ctx, values)`, `OnResume(fn)`, `OnAdopted(fn)` | |
| `CallerOf(params) *Caller` | who asked (`Lang`, `Role`, `Origin`, `Port`) |

## Building

The registry builds Go plugins itself (`CGO_ENABLED=0`, `-trimpath`) for `darwin-arm64`, `darwin-amd64`,
`windows-amd64`, `linux-amd64` and `linux-arm64`, into `bin/<name>` (`bin/<name>.exe` on Windows), from your
release's source — never commit `bin/`. Locally: `go build -o bin/<name> .`, or let `scripts/devhost.py` build it.
