package fpvracepits

import (
	"bytes"
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"net/http"
	"strings"
	"sync"
	"time"

	"github.com/bob9/fpv-race-pits-plugins/sdk/go/protocol"
	"github.com/bob9/fpv-race-pits-plugins/sdk/go/rpc"
)

// Protocol 1.2 helpers: the REST API with the plugin's own token, KV
// storage, sync and health reports, sign-in through this computer's browser,
// ui state, offline mode and the one-time data handover.

// Re-exported 1.2 types.
type (
	Caller     = protocol.Caller
	SyncReport = protocol.SyncReport
	HealthItem = protocol.HealthItem
	KVDoc      = protocol.KVDoc
	Platform   = protocol.Platform
)

// ---- REST ------------------------------------------------------------------

// APIError is a REST problem (RFC 9457) the host answered.
type APIError struct {
	Status int    `json:"status"`
	Code   string `json:"code"`
	Title  string `json:"title"`
	Detail string `json:"detail"`
}

func (e *APIError) Error() string {
	if e.Detail != "" {
		return fmt.Sprintf("%d %s: %s", e.Status, e.Code, e.Detail)
	}
	return fmt.Sprintf("%d %s", e.Status, e.Code)
}

// ErrNoAPI means the host gave this plugin no REST access: its plugin.json
// asks for no apiScopes, or the user hasn't allowed them.
var ErrNoAPI = errors.New("fpvracepits: no REST access (declare apiScopes in plugin.json)")

// APIClient calls the fpv-race-pits REST API (/api/v1) with the plugin's own
// token: only its apiScopes, refreshed (api.refresh) when the host says it is
// no longer valid.
type APIClient struct {
	p    *Plugin
	http *http.Client

	mu     sync.Mutex
	access *protocol.APIAccess
}

// API is the plugin's REST client (valid after initialize).
func (p *Plugin) API() *APIClient {
	p.mu.Lock()
	defer p.mu.Unlock()
	if p.api == nil {
		p.api = &APIClient{p: p, http: &http.Client{Timeout: 60 * time.Second}}
		if p.init != nil && p.init.Host.API != nil {
			a := *p.init.Host.API
			p.api.access = &a
		}
	}
	return p.api
}

// Scopes are the API scopes the token carries.
func (c *APIClient) Scopes() []string {
	c.mu.Lock()
	defer c.mu.Unlock()
	if c.access == nil {
		return nil
	}
	return append([]string(nil), c.access.Scopes...)
}

func (c *APIClient) current() *protocol.APIAccess {
	c.mu.Lock()
	defer c.mu.Unlock()
	return c.access
}

// Refresh asks the host for a new token (api.refresh).
func (c *APIClient) Refresh(ctx context.Context) error {
	var a protocol.APIAccess
	if err := c.p.Call(ctx, protocol.MethodAPIRefresh, struct{}{}, &a); err != nil {
		return err
	}
	c.mu.Lock()
	c.access = &a
	c.mu.Unlock()
	return nil
}

// Get is Do("GET", …).
func (c *APIClient) Get(ctx context.Context, path string, out any) error {
	return c.Do(ctx, http.MethodGet, path, nil, out)
}

// Do sends method path (relative to /api/v1, e.g. "/events") with body as
// JSON and decodes the answer into out (nil: discard). A refused request is
// an *APIError.
func (c *APIClient) Do(ctx context.Context, method, path string, body, out any) error {
	var b []byte
	ct := ""
	if body != nil {
		var err error
		if b, err = json.Marshal(body); err != nil {
			return err
		}
		ct = "application/json"
	}
	return c.sendWith(ctx, method, path, ct, b, body != nil, nil, out)
}

// DoRaw is Do with a body that isn't JSON: a picture, a file, a multipart
// form (contentType says which; "" for none). Headers sets more request
// headers (If-Match, Idempotency-Key); nil for none.
func (c *APIClient) DoRaw(ctx context.Context, method, path, contentType string, body []byte, headers map[string]string, out any) error {
	return c.sendWith(ctx, method, path, contentType, body, body != nil, headers, out)
}

func (c *APIClient) sendWith(ctx context.Context, method, path, contentType string, body []byte, hasBody bool, headers map[string]string, out any) error {
	for attempt := 0; ; attempt++ {
		a := c.current()
		if a == nil || a.URL == "" || a.Token == "" {
			return ErrNoAPI
		}
		var rd io.Reader
		if hasBody {
			rd = bytes.NewReader(body)
		}
		req, err := http.NewRequestWithContext(ctx, method, strings.TrimRight(a.URL, "/")+"/"+strings.TrimLeft(path, "/"), rd)
		if err != nil {
			return err
		}
		req.Header.Set("Authorization", "Bearer "+a.Token)
		req.Header.Set("Accept", "application/json")
		if hasBody && contentType != "" {
			req.Header.Set("Content-Type", contentType)
		}
		for k, v := range headers {
			req.Header.Set(k, v)
		}
		resp, err := c.http.Do(req)
		if err != nil {
			return err
		}
		raw, err := io.ReadAll(io.LimitReader(resp.Body, 64<<20))
		resp.Body.Close()
		if err != nil {
			return err
		}
		if resp.StatusCode == http.StatusUnauthorized && attempt == 0 {
			// Revoked or expired (the user, or a restart of fpv-race-pits): get a new one once.
			if err := c.Refresh(ctx); err == nil {
				continue
			}
		}
		if resp.StatusCode >= 300 {
			e := &APIError{Status: resp.StatusCode}
			_ = json.Unmarshal(raw, e)
			e.Status = resp.StatusCode
			return e
		}
		if out != nil && len(raw) > 0 {
			return json.Unmarshal(raw, out)
		}
		return nil
	}
}

// ---- KV storage ------------------------------------------------------------

// ErrNotFound is a KV document that doesn't exist.
var ErrNotFound = errors.New("fpvracepits: not found")

// ErrConflict is a KV write over a version that changed meanwhile.
var ErrConflict = errors.New("fpvracepits: version conflict")

func kvErr(err error) error {
	switch rpc.ErrorCode(err) {
	case rpc.CodeNotFound:
		return fmt.Errorf("%w: %v", ErrNotFound, err)
	case rpc.CodeInvalidState:
		if strings.Contains(err.Error(), "version") {
			return fmt.Errorf("%w: %v", ErrConflict, err)
		}
	}
	return err
}

// KVOption tunes a KV call.
type KVOption func(*kvOpts)

type kvOpts struct {
	eventID string
	version *int64
}

// ForEvent scopes a document to an event: it is deleted with the event.
func ForEvent(eventID string) KVOption { return func(o *kvOpts) { o.eventID = eventID } }

// IfVersion writes (or deletes) only if the document is still at version v
// (0: it must not exist yet).
func IfVersion(v int64) KVOption { return func(o *kvOpts) { o.version = &v } }

func kvApply(opts []KVOption) kvOpts {
	var o kvOpts
	for _, f := range opts {
		f(&o)
	}
	return o
}

// KVGet reads a document into v and returns its version.
func (p *Plugin) KVGet(ctx context.Context, collection, id string, v any, opts ...KVOption) (int64, error) {
	o := kvApply(opts)
	var d protocol.KVDoc
	if err := p.Call(ctx, protocol.MethodKVGet, protocol.KVKey{Collection: collection, ID: id, EventID: o.eventID}, &d); err != nil {
		return 0, kvErr(err)
	}
	if v != nil {
		if err := json.Unmarshal(d.Data, v); err != nil {
			return d.Version, err
		}
	}
	return d.Version, nil
}

// KVPut writes v as a document and returns its new version.
func (p *Plugin) KVPut(ctx context.Context, collection, id string, v any, opts ...KVOption) (int64, error) {
	o := kvApply(opts)
	raw, err := json.Marshal(v)
	if err != nil {
		return 0, err
	}
	var res protocol.KVPutResult
	err = p.Call(ctx, protocol.MethodKVPut, protocol.KVPutParams{Collection: collection, ID: id, EventID: o.eventID, Version: o.version, Data: raw}, &res)
	return res.Version, kvErr(err)
}

// KVDelete removes a document.
func (p *Plugin) KVDelete(ctx context.Context, collection, id string, opts ...KVOption) error {
	o := kvApply(opts)
	return kvErr(p.Call(ctx, protocol.MethodKVDelete, protocol.KVKey{Collection: collection, ID: id, EventID: o.eventID, Version: o.version}, nil))
}

// KVList lists a collection's documents (one event's with ForEvent), every
// page.
func (p *Plugin) KVList(ctx context.Context, collection string, opts ...KVOption) ([]protocol.KVDoc, error) {
	o := kvApply(opts)
	var out []protocol.KVDoc
	after := ""
	for {
		var res protocol.KVListResult
		if err := p.Call(ctx, protocol.MethodKVList, protocol.KVListParams{Collection: collection, EventID: o.eventID, After: after}, &res); err != nil {
			return out, kvErr(err)
		}
		out = append(out, res.Docs...)
		if res.Next == "" {
			return out, nil
		}
		after = res.Next
	}
}

// ---- reports, sign-in, ui state ----------------------------------------------

// ReportSync tells the host how the plugin's sync is doing (offline mode, the
// header and Settings show it).
func (p *Plugin) ReportSync(ctx context.Context, r SyncReport) error {
	return p.Call(ctx, protocol.MethodSyncReport, r, nil)
}

// ReportHealth replaces the plugin's health lines (kept 2 minutes: report
// again at least every minute while they hold).
func (p *Plugin) ReportHealth(ctx context.Context, items ...HealthItem) error {
	if items == nil {
		items = []HealthItem{}
	}
	return p.Call(ctx, protocol.MethodHealthReport, protocol.HealthReport{Items: items}, nil)
}

// AuthLoopback starts a sign-in that comes back to this computer: put
// CallbackURL and State in the sign-in request; the host calls OnAuthCallback
// when the browser returns. port is the action's Caller.Port (0: the app's).
func (p *Plugin) AuthLoopback(ctx context.Context, label string, port int) (protocol.AuthLoopbackResult, error) {
	var res protocol.AuthLoopbackResult
	err := p.Call(ctx, protocol.MethodAuthLoopback, protocol.AuthLoopbackParams{Label: label, Port: port}, &res)
	return res, err
}

// SetUIState merges values the app's screens read (slot and command "when"
// conditions, e.g. {"linked": true}); a nil value removes a key.
func (p *Plugin) SetUIState(ctx context.Context, values map[string]any) error {
	st := protocol.UIState{}
	for k, v := range values {
		b, err := json.Marshal(v)
		if err != nil {
			return err
		}
		st[k] = b
	}
	return p.Call(ctx, protocol.MethodUISetState, st, nil)
}

// OnResume runs when offline mode goes off (netmode.resume): send what waits.
func (p *Plugin) OnResume(fn func(ctx context.Context)) {
	p.Handle(protocol.MethodNetmodeResume, func(ctx context.Context, _ json.RawMessage) (any, error) {
		p.mu.Lock()
		if p.init != nil {
			p.init.Host.Offline = false
		}
		p.mu.Unlock()
		fn(ctx)
		return nil, nil
	})
}

// OnAuthCallback answers the browser's return from an AuthLoopback sign-in.
func (p *Plugin) OnAuthCallback(fn func(ctx context.Context, cb protocol.AuthCallbackParams) (protocol.AuthCallbackResult, error)) {
	p.Handle(protocol.MethodAuthCallback, func(ctx context.Context, params json.RawMessage) (any, error) {
		var cb protocol.AuthCallbackParams
		if err := json.Unmarshal(params, &cb); err != nil {
			return nil, rpc.Errorf(rpc.CodeInvalidParams, "auth.callback: %v", err)
		}
		return fn(ctx, cb)
	})
}

// OnAdopted runs once, after the host handed over the built-in
// predecessor's data (it is in KV now).
func (p *Plugin) OnAdopted(fn func(ctx context.Context, a protocol.AdoptedParams)) {
	p.Handle(protocol.MethodMigrateAdopted, func(ctx context.Context, params json.RawMessage) (any, error) {
		var a protocol.AdoptedParams
		_ = json.Unmarshal(params, &a)
		fn(ctx, a)
		return nil, nil
	})
}

// Offline reports offline mode as the host last said (initialize, then
// netmode.resume).
func (p *Plugin) Offline() bool {
	p.mu.RLock()
	defer p.mu.RUnlock()
	return p.init != nil && p.init.Host.Offline
}

// CallerOf reads "_caller" from an action's (or sync.*'s) params: the
// reader's language and role, and the port their browser reached the app on.
func CallerOf(params json.RawMessage) *Caller {
	var x struct {
		C *Caller `json:"_caller"`
	}
	_ = json.Unmarshal(params, &x)
	return x.C
}
