package rpc

import (
	"context"
	"encoding/json"
	"errors"
	"fmt"
	"io"
	"strings"
	"sync"
	"testing"
	"time"
)

func TestLineStreamFraming(t *testing.T) {
	big := strings.Repeat("x", 300_000)                                          // larger than the bufio buffer
	in := "\n" + `{"a":1}` + "\r\n\n" + `{"b":"` + big + `"}` + "\n" + `{"c":3}` // last line has no newline
	s := NewLineStream(strings.NewReader(in), io.Discard, nil, 0)
	want := []string{`{"a":1}`, `{"b":"` + big + `"}`, `{"c":3}`}
	for i, w := range want {
		got, err := s.ReadMessage()
		if err != nil {
			t.Fatalf("msg %d: %v", i, err)
		}
		if string(got) != w {
			t.Fatalf("msg %d: got %d bytes, want %d", i, len(got), len(w))
		}
	}
	if _, err := s.ReadMessage(); err != io.EOF {
		t.Fatalf("want EOF, got %v", err)
	}
}

func TestLineStreamTooLong(t *testing.T) {
	in := `{"x":"` + strings.Repeat("y", 1000) + `"}` + "\n" + `{"ok":true}` + "\n"
	s := NewLineStream(strings.NewReader(in), io.Discard, nil, 100)
	_, err := s.ReadMessage()
	var tl *TooLongError
	if !errors.As(err, &tl) {
		t.Fatalf("want TooLongError, got %v", err)
	}
	got, err := s.ReadMessage()
	if err != nil || string(got) != `{"ok":true}` {
		t.Fatalf("after skip: %q %v", got, err)
	}
}

// pipePair returns two connected Conns.
func pipePair(t *testing.T, ha, hb Handler, bad func([]byte, error)) (*Conn, *Conn) {
	ar, bw := io.Pipe()
	br, aw := io.Pipe()
	a := NewConn(NewLineStream(ar, aw, multiCloser{ar, aw}, 0), Options{Handler: ha, OnBadMessage: bad})
	b := NewConn(NewLineStream(br, bw, multiCloser{br, bw}, 0), Options{Handler: hb, OnBadMessage: bad})
	a.Start()
	b.Start()
	t.Cleanup(func() { a.Close(); b.Close() })
	return a, b
}

type multiCloser []io.Closer

func (m multiCloser) Close() error {
	for _, c := range m {
		c.Close()
	}
	return nil
}

func TestConcurrentCalls(t *testing.T) {
	h := func(ctx context.Context, method string, params json.RawMessage) (any, error) {
		switch method {
		case "echo":
			var v int
			json.Unmarshal(params, &v)
			time.Sleep(time.Duration(v%7) * time.Millisecond) // reorder responses
			return v * 2, nil
		case "fail":
			return nil, Errorf(CodePermissionDenied, "nope")
		case "boom":
			panic("kaboom")
		}
		return nil, ErrMethodNotFound
	}
	a, _ := pipePair(t, nil, h, nil)
	var wg sync.WaitGroup
	for i := 0; i < 200; i++ {
		wg.Add(1)
		go func(i int) {
			defer wg.Done()
			var got int
			if err := a.Call(context.Background(), "echo", i, &got); err != nil || got != i*2 {
				t.Errorf("echo %d: got %d err %v", i, got, err)
			}
		}(i)
	}
	wg.Wait()
	if err := a.Call(context.Background(), "fail", nil, nil); ErrorCode(err) != CodePermissionDenied {
		t.Fatalf("fail: %v", err)
	}
	if err := a.Call(context.Background(), "nope", nil, nil); ErrorCode(err) != CodeMethodNotFound {
		t.Fatalf("nope: %v", err)
	}
	if err := a.Call(context.Background(), "boom", nil, nil); ErrorCode(err) != CodeInternalError {
		t.Fatalf("boom: %v", err)
	}
}

func TestTimeoutAndCancel(t *testing.T) {
	cancelled := make(chan struct{})
	h := func(ctx context.Context, method string, params json.RawMessage) (any, error) {
		<-ctx.Done()
		close(cancelled)
		return nil, ctx.Err()
	}
	a, _ := pipePair(t, nil, h, nil)
	ctx, cancel := context.WithTimeout(context.Background(), 50*time.Millisecond)
	defer cancel()
	err := a.Call(ctx, "slow", nil, nil)
	if ErrorCode(err) != CodeTimeout {
		t.Fatalf("want timeout, got %v", err)
	}
	select {
	case <-cancelled:
	case <-time.After(2 * time.Second):
		t.Fatal("peer handler was not cancelled")
	}
}

func TestNotificationsOrderedAndBadLinesTolerated(t *testing.T) {
	var mu sync.Mutex
	var got []int
	done := make(chan struct{})
	h := func(ctx context.Context, method string, params json.RawMessage) (any, error) {
		var v int
		json.Unmarshal(params, &v)
		mu.Lock()
		got = append(got, v)
		if len(got) == 500 {
			close(done)
		}
		mu.Unlock()
		return nil, nil
	}
	var bad int
	var badMu sync.Mutex
	onBad := func([]byte, error) { badMu.Lock(); bad++; badMu.Unlock() }
	// Inject a garbage line directly into b's input.
	ar, bw := io.Pipe()
	br, aw := io.Pipe()
	_ = ar
	b := NewConn(NewLineStream(br, bw, nil, 0), Options{Handler: h, OnBadMessage: onBad})
	b.Start()
	defer b.Close()
	go io.Copy(io.Discard, ar)
	fmt.Fprintln(aw, "hello I am a stray print")
	for i := 0; i < 500; i++ {
		fmt.Fprintf(aw, `{"jsonrpc":"2.0","method":"n","params":%d}`+"\n", i)
	}
	select {
	case <-done:
	case <-time.After(5 * time.Second):
		t.Fatal("timeout waiting for notifications")
	}
	for i, v := range got {
		if v != i {
			t.Fatalf("out of order at %d: %d", i, v)
		}
	}
	badMu.Lock()
	defer badMu.Unlock()
	if bad != 1 {
		t.Fatalf("bad lines = %d, want 1", bad)
	}
}

func TestCloseFailsPending(t *testing.T) {
	block := make(chan struct{})
	h := func(ctx context.Context, method string, params json.RawMessage) (any, error) {
		<-block
		return nil, nil
	}
	a, b := pipePair(t, nil, h, nil)
	errc := make(chan error, 1)
	go func() { errc <- a.Call(context.Background(), "x", nil, nil) }()
	time.Sleep(20 * time.Millisecond)
	b.Close()
	select {
	case err := <-errc:
		if err == nil {
			t.Fatal("want error")
		}
	case <-time.After(2 * time.Second):
		t.Fatal("call not failed on close")
	}
	close(block)
}
