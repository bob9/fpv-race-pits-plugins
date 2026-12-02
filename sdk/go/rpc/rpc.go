// Package rpc is a small, symmetric JSON-RPC 2.0 connection used by both the
// fpv-race-pits host and plugins. Either side may send requests and notifications;
// incoming requests run concurrently, incoming notifications are delivered in
// order on a single goroutine (so bus events stay ordered).
//
// Framing is pluggable (see Stream): newline-delimited JSON for stdio, or one
// message per WebSocket text frame.
package rpc

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"strconv"
	"sync"
	"sync/atomic"
	"time"
)

// Standard and fpv-race-pits-specific error codes. See docs/plugins/PROTOCOL.md §8.
const (
	CodeParseError     = -32700
	CodeInvalidRequest = -32600
	CodeMethodNotFound = -32601
	CodeInvalidParams  = -32602
	CodeInternalError  = -32603

	CodePermissionDenied = -32000
	CodeNotSupported     = -32001
	CodeNotInitialized   = -32002
	CodeTimeout          = -32003
	CodeNotFound         = -32004
	CodeBusy             = -32005
	CodeUnavailable      = -32006
	CodeIncompatible     = -32007
	CodeCancelled        = -32008
	CodeInvalidState     = -32009
	CodeHardwareError    = -32010
	// 1.2 sign-in sites (signin.*): this laptop isn't signed in to the site,
	// or the site no longer accepts its sign-in. Either way the person signs
	// in on the app's sign-in screen; nothing waiting is lost.
	CodeSignedOut   = -32011
	CodeSignInAgain = -32012
)

// CancelMethod is the notification used to cancel an in-flight request.
const CancelMethod = "$/cancel"

// Error is a JSON-RPC error object. Handlers may return *Error to control the
// code; any other error becomes CodeInternalError.
type Error struct {
	Code    int             `json:"code"`
	Message string          `json:"message"`
	Data    json.RawMessage `json:"data,omitempty"`
}

func (e *Error) Error() string { return fmt.Sprintf("rpc error %d: %s", e.Code, e.Message) }

// Errorf builds an *Error.
func Errorf(code int, format string, args ...any) *Error {
	return &Error{Code: code, Message: fmt.Sprintf(format, args...)}
}

// ErrorCode returns the JSON-RPC code of err, or 0 if err is not an *Error.
func ErrorCode(err error) int {
	var e *Error
	if errors.As(err, &e) {
		return e.Code
	}
	return 0
}

// ErrClosed is returned for calls on a closed connection.
var ErrClosed = errors.New("rpc: connection closed")

// Message is the wire envelope (request, notification or response).
type Message struct {
	JSONRPC string          `json:"jsonrpc"`
	ID      json.RawMessage `json:"id,omitempty"`
	Method  string          `json:"method,omitempty"`
	Params  json.RawMessage `json:"params,omitempty"`
	Result  json.RawMessage `json:"result,omitempty"`
	Error   *Error          `json:"error,omitempty"`
}

func (m *Message) isRequest() bool      { return m.Method != "" && len(m.ID) > 0 }
func (m *Message) isNotification() bool { return m.Method != "" && len(m.ID) == 0 }
func (m *Message) isResponse() bool     { return m.Method == "" && len(m.ID) > 0 }

// Handler serves incoming requests and notifications. For notifications the
// result is discarded. Return *Error for a specific code; return
// ErrMethodNotFound (or nil handler) for unknown methods.
type Handler func(ctx context.Context, method string, params json.RawMessage) (any, error)

// ErrMethodNotFound may be returned by a Handler for unknown methods.
var ErrMethodNotFound = &Error{Code: CodeMethodNotFound, Message: "method not found"}

// Options tune a Conn.
type Options struct {
	// Handler serves the peer's requests/notifications. nil = method not found.
	Handler Handler
	// CallTimeout applies to Call when ctx has no deadline. 0 = 30s; <0 = none.
	CallTimeout time.Duration
	// OnBadMessage is called for frames that are not valid JSON-RPC (e.g. a
	// stray print on stdout). The connection keeps running.
	OnBadMessage func(raw []byte, err error)
	// OutQueue is the outbound queue length (default 1024).
	OutQueue int
	// NotifyQueue is the inbound notification queue length (default 1024).
	// When full, reading blocks (backpressure).
	NotifyQueue int
}

// Conn is a bidirectional JSON-RPC 2.0 connection.
type Conn struct {
	s    Stream
	opts Options

	nextID  atomic.Int64
	mu      sync.Mutex
	pending map[string]chan *Message
	active  map[string]context.CancelFunc // inbound requests in flight

	out    chan []byte
	notifs chan *Message

	closeOnce sync.Once
	done      chan struct{}
	errMu     sync.Mutex
	err       error
	wg        sync.WaitGroup
}

// NewConn wraps a stream. Call Start to begin processing.
func NewConn(s Stream, opts Options) *Conn {
	if opts.CallTimeout == 0 {
		opts.CallTimeout = 30 * time.Second
	}
	if opts.OutQueue <= 0 {
		opts.OutQueue = 1024
	}
	if opts.NotifyQueue <= 0 {
		opts.NotifyQueue = 1024
	}
	return &Conn{
		s:       s,
		opts:    opts,
		pending: map[string]chan *Message{},
		active:  map[string]context.CancelFunc{},
		out:     make(chan []byte, opts.OutQueue),
		notifs:  make(chan *Message, opts.NotifyQueue),
		done:    make(chan struct{}),
	}
}

// Start launches the read, write and notification goroutines.
func (c *Conn) Start() {
	c.wg.Add(3)
	go c.readLoop()
	go c.writeLoop()
	go c.notifyLoop()
}

// Done is closed when the connection ends.
func (c *Conn) Done() <-chan struct{} { return c.done }

// Err returns why the connection ended (nil while open, or io.EOF etc).
func (c *Conn) Err() error {
	c.errMu.Lock()
	defer c.errMu.Unlock()
	return c.err
}

// Close ends the connection; pending calls fail with ErrClosed.
func (c *Conn) Close() error { c.fail(ErrClosed); return nil }

// Wait blocks until all goroutines have exited (after Done).
func (c *Conn) Wait() { c.wg.Wait() }

func (c *Conn) fail(err error) {
	c.closeOnce.Do(func() {
		c.errMu.Lock()
		c.err = err
		c.errMu.Unlock()
		close(c.done)
		_ = c.s.Close()
		c.mu.Lock()
		for _, cancel := range c.active {
			cancel()
		}
		c.mu.Unlock()
	})
}

// Call sends a request and decodes the result into result (may be nil).
func (c *Conn) Call(ctx context.Context, method string, params any, result any) error {
	if _, ok := ctx.Deadline(); !ok && c.opts.CallTimeout > 0 {
		var cancel context.CancelFunc
		ctx, cancel = context.WithTimeout(ctx, c.opts.CallTimeout)
		defer cancel()
	}
	raw, err := marshalParams(params)
	if err != nil {
		return err
	}
	id := strconv.FormatInt(c.nextID.Add(1), 10)
	ch := make(chan *Message, 1)
	c.mu.Lock()
	c.pending[id] = ch
	c.mu.Unlock()
	defer func() {
		c.mu.Lock()
		delete(c.pending, id)
		c.mu.Unlock()
	}()
	if err := c.send(ctx, &Message{JSONRPC: "2.0", ID: json.RawMessage(id), Method: method, Params: raw}); err != nil {
		return err
	}
	select {
	case resp := <-ch:
		if resp.Error != nil {
			return resp.Error
		}
		if result != nil && len(resp.Result) > 0 {
			if err := json.Unmarshal(resp.Result, result); err != nil {
				return fmt.Errorf("rpc: decode %s result: %w", method, err)
			}
		}
		return nil
	case <-ctx.Done():
		// Best effort: tell the peer to stop working on it.
		_ = c.trySend(&Message{JSONRPC: "2.0", Method: CancelMethod, Params: json.RawMessage(`{"id":` + id + `}`)})
		if errors.Is(ctx.Err(), context.DeadlineExceeded) {
			return &Error{Code: CodeTimeout, Message: method + ": timed out"}
		}
		return &Error{Code: CodeCancelled, Message: method + ": cancelled"}
	case <-c.done:
		return ErrClosed
	}
}

// Notify sends a notification, blocking until it is queued (or ctx/conn ends).
func (c *Conn) Notify(ctx context.Context, method string, params any) error {
	raw, err := marshalParams(params)
	if err != nil {
		return err
	}
	return c.send(ctx, &Message{JSONRPC: "2.0", Method: method, Params: raw})
}

func marshalParams(params any) (json.RawMessage, error) {
	switch v := params.(type) {
	case nil:
		return nil, nil
	case json.RawMessage:
		return v, nil
	default:
		return json.Marshal(v)
	}
}

func (c *Conn) encode(m *Message) ([]byte, error) { return json.Marshal(m) }

func (c *Conn) send(ctx context.Context, m *Message) error {
	b, err := c.encode(m)
	if err != nil {
		return err
	}
	select {
	case <-c.done:
		return ErrClosed
	default:
	}
	select {
	case c.out <- b:
		return nil
	case <-ctx.Done():
		return ctx.Err()
	case <-c.done:
		return ErrClosed
	}
}

func (c *Conn) trySend(m *Message) error {
	b, err := c.encode(m)
	if err != nil {
		return err
	}
	select {
	case c.out <- b:
		return nil
	default:
		return errors.New("rpc: outbound queue full")
	}
}

func (c *Conn) writeLoop() {
	defer c.wg.Done()
	for {
		select {
		case b := <-c.out:
			if err := c.s.WriteMessage(b); err != nil {
				c.fail(err)
				return
			}
		case <-c.done:
			return
		}
	}
}

func (c *Conn) readLoop() {
	defer c.wg.Done()
	for {
		raw, err := c.s.ReadMessage()
		if err != nil {
			var tl *TooLongError
			if errors.As(err, &tl) {
				c.bad(nil, err)
				continue
			}
			c.fail(err)
			return
		}
		var m Message
		if err := json.Unmarshal(raw, &m); err != nil || m.JSONRPC != "2.0" {
			if err == nil {
				err = errors.New(`missing "jsonrpc":"2.0"`)
			}
			c.bad(raw, err)
			continue
		}
		switch {
		case m.isResponse():
			c.mu.Lock()
			ch := c.pending[string(m.ID)]
			c.mu.Unlock()
			if ch != nil {
				select {
				case ch <- &m:
				default: // duplicate response; ignore
				}
			}
		case m.isRequest():
			c.serveRequest(&m)
		case m.isNotification():
			if m.Method == CancelMethod {
				var p struct {
					ID json.RawMessage `json:"id"`
				}
				_ = json.Unmarshal(m.Params, &p)
				c.mu.Lock()
				if cancel := c.active[string(p.ID)]; cancel != nil {
					cancel()
				}
				c.mu.Unlock()
				continue
			}
			select {
			case c.notifs <- &m:
			case <-c.done:
				return
			}
		default:
			c.bad(raw, errors.New("not a request, notification or response"))
		}
	}
}

func (c *Conn) bad(raw []byte, err error) {
	if c.opts.OnBadMessage != nil {
		c.opts.OnBadMessage(raw, err)
	}
}

func (c *Conn) serveRequest(m *Message) {
	ctx, cancel := context.WithCancel(context.Background())
	key := string(m.ID)
	c.mu.Lock()
	c.active[key] = cancel
	c.mu.Unlock()
	c.wg.Add(1)
	go func() {
		defer c.wg.Done()
		defer func() {
			c.mu.Lock()
			delete(c.active, key)
			c.mu.Unlock()
			cancel()
		}()
		res, err := c.invoke(ctx, m)
		resp := &Message{JSONRPC: "2.0", ID: m.ID}
		if err != nil {
			resp.Error = toError(err)
		} else {
			b, merr := json.Marshal(res)
			if merr != nil {
				resp.Error = &Error{Code: CodeInternalError, Message: "marshal result: " + merr.Error()}
			} else {
				resp.Result = b
			}
		}
		_ = c.send(context.Background(), resp)
	}()
}

func (c *Conn) invoke(ctx context.Context, m *Message) (res any, err error) {
	defer func() {
		if r := recover(); r != nil {
			err = &Error{Code: CodeInternalError, Message: fmt.Sprintf("panic in %s: %v", m.Method, r)}
		}
	}()
	if c.opts.Handler == nil {
		return nil, ErrMethodNotFound
	}
	return c.opts.Handler(ctx, m.Method, m.Params)
}

func toError(err error) *Error {
	var e *Error
	if errors.As(err, &e) {
		return e
	}
	if errors.Is(err, context.Canceled) {
		return &Error{Code: CodeCancelled, Message: err.Error()}
	}
	if errors.Is(err, context.DeadlineExceeded) {
		return &Error{Code: CodeTimeout, Message: err.Error()}
	}
	return &Error{Code: CodeInternalError, Message: err.Error()}
}

func (c *Conn) notifyLoop() {
	defer c.wg.Done()
	for {
		select {
		case m := <-c.notifs:
			if c.opts.Handler != nil {
				func() {
					defer func() { _ = recover() }()
					_, _ = c.opts.Handler(context.Background(), m.Method, m.Params)
				}()
			}
		case <-c.done:
			return
		}
	}
}
