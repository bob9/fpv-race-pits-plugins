// Package fpvracepits is the Go SDK for fpv-race-pits plugins.
//
//	p := fpvracepits.New()
//	p.OnEvent("race.lap", func(ctx context.Context, ev fpvracepits.Event) {
//		p.Logf(fpvracepits.LevelInfo, "lap: %s", ev.Data)
//	})
//	if err := p.Run(); err != nil { log.Fatal(err) }
//
// The plugin is launched by the host and speaks JSON-RPC 2.0 over
// stdin/stdout (docs/plugins/PROTOCOL.md). Run redirects os.Stdout to stderr
// so stray prints can't corrupt the protocol stream; stderr is captured into
// the plugin's log in the host UI.
package fpvracepits

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"os"
	"sync"

	"github.com/bob9/fpv-race-pits-plugins/sdk/go/protocol"
	"github.com/bob9/fpv-race-pits-plugins/sdk/go/rpc"
)

// Re-exported protocol types for convenience.
type (
	Event            = protocol.Event
	InitializeParams = protocol.InitializeParams
	Panel            = protocol.Panel
)

// Log levels.
const (
	LevelDebug = protocol.LevelDebug
	LevelInfo  = protocol.LevelInfo
	LevelWarn  = protocol.LevelWarn
	LevelError = protocol.LevelError
)

// HandlerFunc serves a host → plugin request.
type HandlerFunc func(ctx context.Context, params json.RawMessage) (any, error)

// EventFunc handles a bus event. Events are delivered in order, one at a
// time; do slow work in a goroutine.
type EventFunc func(ctx context.Context, ev Event)

type eventHandler struct {
	pattern string
	fn      EventFunc
}

// Plugin is one plugin process's connection to the host.
type Plugin struct {
	mu         sync.RWMutex
	conn       *rpc.Conn
	handlers   map[string]HandlerFunc
	events     []eventHandler
	caps       map[string]any
	subscribe  []string
	init       *protocol.InitializeParams
	settings   json.RawMessage
	onInit     func(ctx context.Context, p *protocol.InitializeParams) error
	onReady    func(ctx context.Context)
	onShutdown func(ctx context.Context)
	onSettings func(settings json.RawMessage)
	shutdown   chan struct{}
	shutOnce   sync.Once
	ready      chan struct{}
	readyOnce  sync.Once
	api        *APIClient // 1.2: REST with the plugin's own token (v12.go)
}

// New creates a plugin. Register handlers, then call Run.
func New() *Plugin {
	return &Plugin{
		handlers: map[string]HandlerFunc{},
		caps:     map[string]any{},
		shutdown: make(chan struct{}),
		ready:    make(chan struct{}),
	}
}

// Provide declares a capability with its details object (e.g.
// protocol.TimerInfo for "timer"; nil for none). Capabilities must also be
// listed in plugin.json. Registering an event handler implies "events".
func (p *Plugin) Provide(capability string, details any) {
	p.mu.Lock()
	defer p.mu.Unlock()
	if details == nil {
		details = struct{}{}
	}
	p.caps[capability] = details
}

// OnEvent subscribes to a topic pattern ("race.lap", "race.*", "*").
func (p *Plugin) OnEvent(pattern string, fn EventFunc) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.events = append(p.events, eventHandler{pattern, fn})
	p.subscribe = append(p.subscribe, pattern)
	if _, ok := p.caps[protocol.CapEvents]; !ok {
		p.caps[protocol.CapEvents] = struct{}{}
	}
}

// Handle registers a handler for a host → plugin request method.
func (p *Plugin) Handle(method string, fn HandlerFunc) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.handlers[method] = fn
}

// OnInit runs during initialize, before the plugin reports ready. Returning
// an error fails startup (the host shows it as the plugin's last error).
func (p *Plugin) OnInit(fn func(ctx context.Context, params *InitializeParams) error) {
	p.onInit = fn
}

// OnReady runs once the host has sent "initialized"; host requests (Publish,
// Call...) are allowed from here on.
func (p *Plugin) OnReady(fn func(ctx context.Context)) { p.onReady = fn }

// OnShutdown runs when the host asks the plugin to stop.
func (p *Plugin) OnShutdown(fn func(ctx context.Context)) { p.onShutdown = fn }

// OnSettingsChanged runs when the user edits the plugin's settings.
func (p *Plugin) OnSettingsChanged(fn func(settings json.RawMessage)) { p.onSettings = fn }

// Init returns the initialize params (nil before initialize).
func (p *Plugin) Init() *InitializeParams {
	p.mu.RLock()
	defer p.mu.RUnlock()
	return p.init
}

// Settings decodes the current settings into v.
func (p *Plugin) Settings(v any) error {
	p.mu.RLock()
	raw := p.settings
	p.mu.RUnlock()
	if len(raw) == 0 {
		raw = json.RawMessage("{}")
	}
	return json.Unmarshal(raw, v)
}

// Ready is closed after the host's "initialized" notification.
func (p *Plugin) Ready() <-chan struct{} { return p.ready }

// Done is closed when the host requested shutdown or the connection ended.
// Background goroutines should stop when it closes; Run returns once the
// host closes the stream.
func (p *Plugin) Done() <-chan struct{} { return p.shutdown }

// ErrNotConnected is returned when calling the host before Run.
var ErrNotConnected = errors.New("fpvracepits: not connected")

// Call sends a request to the host.
func (p *Plugin) Call(ctx context.Context, method string, params, result any) error {
	p.mu.RLock()
	c := p.conn
	p.mu.RUnlock()
	if c == nil {
		return ErrNotConnected
	}
	return c.Call(ctx, method, params, result)
}

// Notify sends a notification to the host.
func (p *Plugin) Notify(ctx context.Context, method string, params any) error {
	p.mu.RLock()
	c := p.conn
	p.mu.RUnlock()
	if c == nil {
		return ErrNotConnected
	}
	return c.Notify(ctx, method, params)
}

// Publish puts data on the host bus. Plugins may always publish under
// "plugin.<id>."; other topics must be declared in plugin.json "publish".
func (p *Plugin) Publish(ctx context.Context, topic string, data any) error {
	raw, err := json.Marshal(data)
	if err != nil {
		return err
	}
	return p.Call(ctx, protocol.MethodBusPublish, protocol.PublishParams{Topic: topic, Data: raw}, nil)
}

// Topic returns "plugin.<id>.<name>", the plugin's own namespace.
func (p *Plugin) Topic(name string) string {
	id := ""
	if in := p.Init(); in != nil {
		id = in.Plugin.ID
	}
	return protocol.PluginTopicPrefix(id) + name
}

// Subscribe adds topic patterns at runtime (use OnEvent to handle them).
func (p *Plugin) Subscribe(ctx context.Context, patterns ...string) error {
	return p.Call(ctx, protocol.MethodBusSubscribe, protocol.SubscribeParams{Topics: patterns}, nil)
}

// Log writes to the plugin's log in the host (fields are optional key/value pairs).
func (p *Plugin) Log(level, msg string, kv ...any) {
	var fields map[string]any
	if len(kv) > 0 {
		fields = map[string]any{}
		for i := 0; i+1 < len(kv); i += 2 {
			fields[fmt.Sprint(kv[i])] = kv[i+1]
		}
	}
	if err := p.Notify(context.Background(), protocol.MethodLog, protocol.LogParams{Level: level, Message: msg, Fields: fields}); err != nil {
		fmt.Fprintf(os.Stderr, "[%s] %s\n", level, msg)
	}
}

// Logf is Log with formatting.
func (p *Plugin) Logf(level, format string, args ...any) { p.Log(level, fmt.Sprintf(format, args...)) }

// SetSettings merges values into the stored settings.
func (p *Plugin) SetSettings(ctx context.Context, values any) error {
	raw, err := json.Marshal(values)
	if err != nil {
		return err
	}
	return p.Call(ctx, protocol.MethodSettingsSet, protocol.SettingsSetParams{Values: raw}, nil)
}

// RegisterPanel adds a UI panel at runtime (static panels go in plugin.json).
func (p *Plugin) RegisterPanel(ctx context.Context, panel Panel) error {
	return p.Call(ctx, protocol.MethodUIRegisterPanel, panel, nil)
}

// NotifyUser shows a toast in fpv-race-pits (needs the "notifications"
// permission). level: info, success, warning or error.
func (p *Plugin) NotifyUser(ctx context.Context, level, message string) error {
	return p.Call(ctx, protocol.MethodUINotify, protocol.NotifyParams{Level: level, Message: message}, nil)
}

// PublishFeed sets the latest value of a feed declared in
// contributes.feeds (custom screens can bind a widget to it).
func (p *Plugin) PublishFeed(ctx context.Context, feed string, data any) error {
	raw, err := json.Marshal(data)
	if err != nil {
		return err
	}
	return p.Call(ctx, protocol.MethodFeedsPublish, protocol.FeedPublishParams{Feed: feed, Data: raw}, nil)
}

// Fetch makes an HTTP request through fpv-race-pits (needs "network" and the host
// in networkHosts).
func (p *Plugin) Fetch(ctx context.Context, req protocol.FetchParams) (protocol.FetchResult, error) {
	var res protocol.FetchResult
	err := p.Call(ctx, protocol.MethodNetFetch, req, &res)
	return res, err
}

// Run serves the host over stdin/stdout until shutdown or EOF.
func (p *Plugin) Run() error {
	stdout := os.Stdout
	os.Stdout = os.Stderr // protect the protocol stream from stray prints
	return p.RunStream(rpc.NewLineStream(os.Stdin, stdout, nil, 0))
}

// RunStream serves the host over an arbitrary stream (tests, WebSocket).
func (p *Plugin) RunStream(s rpc.Stream) error {
	c := rpc.NewConn(s, rpc.Options{Handler: p.handle, CallTimeout: -1})
	p.mu.Lock()
	p.conn = c
	p.mu.Unlock()
	c.Start()
	<-c.Done()
	p.stop()
	c.Wait()
	if err := c.Err(); err != nil && !errors.Is(err, io.EOF) && !errors.Is(err, rpc.ErrClosed) && !errors.Is(err, os.ErrClosed) {
		return err
	}
	return nil
}

func (p *Plugin) stop() { p.shutOnce.Do(func() { close(p.shutdown) }) }

func (p *Plugin) handle(ctx context.Context, method string, params json.RawMessage) (any, error) {
	switch method {
	case protocol.MethodInitialize:
		return p.initialize(ctx, params)
	case protocol.MethodInitialized:
		p.readyOnce.Do(func() {
			close(p.ready)
			if p.onReady != nil {
				go p.onReady(context.Background())
			}
		})
		return nil, nil
	case protocol.MethodPing:
		return struct{}{}, nil
	case protocol.MethodShutdown:
		if p.onShutdown != nil {
			p.onShutdown(ctx)
		}
		// Signal Done; the host closes the stream after our reply, which
		// ends Run.
		p.stop()
		return struct{}{}, nil
	case protocol.MethodEvent:
		var ev Event
		if err := json.Unmarshal(params, &ev); err != nil {
			return nil, nil
		}
		p.mu.RLock()
		hs := append([]eventHandler(nil), p.events...)
		p.mu.RUnlock()
		for _, h := range hs {
			if protocol.MatchTopic(h.pattern, ev.Topic) {
				h.fn(ctx, ev)
			}
		}
		return nil, nil
	case protocol.MethodSettingsChanged:
		var s struct {
			Settings json.RawMessage `json:"settings"`
		}
		_ = json.Unmarshal(params, &s)
		p.mu.Lock()
		p.settings = s.Settings
		p.mu.Unlock()
		if p.onSettings != nil {
			p.onSettings(s.Settings)
		}
		return nil, nil
	}
	p.mu.RLock()
	h := p.handlers[method]
	p.mu.RUnlock()
	if h == nil {
		return nil, rpc.ErrMethodNotFound
	}
	return h(ctx, params)
}

func (p *Plugin) initialize(ctx context.Context, params json.RawMessage) (any, error) {
	var in protocol.InitializeParams
	if err := json.Unmarshal(params, &in); err != nil {
		return nil, rpc.Errorf(rpc.CodeInvalidParams, "initialize: %v", err)
	}
	major, _, ok := protocol.ParseVersion(in.ProtocolVersion)
	if !ok || major != protocol.Major {
		return nil, rpc.Errorf(rpc.CodeIncompatible, "plugin speaks protocol %s, host offered %q", protocol.Version, in.ProtocolVersion)
	}
	p.mu.Lock()
	p.init = &in
	p.settings = in.Settings
	p.mu.Unlock()
	if p.onInit != nil {
		if err := p.onInit(ctx, &in); err != nil {
			return nil, err
		}
	}
	p.mu.RLock()
	defer p.mu.RUnlock()
	res := protocol.InitializeResult{
		ProtocolVersion: protocol.Version,
		Capabilities:    map[string]json.RawMessage{},
		Subscribe:       append([]string(nil), p.subscribe...),
	}
	for k, v := range p.caps {
		b, err := json.Marshal(v)
		if err != nil {
			return nil, err
		}
		res.Capabilities[k] = b
	}
	return res, nil
}
