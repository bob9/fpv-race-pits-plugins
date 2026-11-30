package rpc

import (
	"bufio"
	"bytes"
	"fmt"
	"io"
	"sync"
)

// Stream is a message-framed transport.
type Stream interface {
	// ReadMessage returns the next complete message. A *TooLongError is
	// recoverable (the oversized message was skipped); other errors end the
	// connection.
	ReadMessage() ([]byte, error)
	WriteMessage([]byte) error
	Close() error
}

// DefaultMaxMessage is the default maximum size of one message (64 MiB).
const DefaultMaxMessage = 64 << 20

// TooLongError reports a message over the size limit; it was discarded.
type TooLongError struct{ Limit int }

func (e *TooLongError) Error() string {
	return fmt.Sprintf("rpc: message exceeds %d bytes; skipped", e.Limit)
}

// LineStream frames messages as newline-delimited JSON (the stdio transport).
type LineStream struct {
	r      *bufio.Reader
	w      io.Writer
	closer io.Closer
	max    int
	wmu    sync.Mutex
}

// NewLineStream reads from r and writes to w. closer (may be nil) is closed by
// Close. max <= 0 means DefaultMaxMessage.
func NewLineStream(r io.Reader, w io.Writer, closer io.Closer, max int) *LineStream {
	if max <= 0 {
		max = DefaultMaxMessage
	}
	return &LineStream{r: bufio.NewReaderSize(r, 64<<10), w: w, closer: closer, max: max}
}

// ReadMessage returns the next non-empty line without its terminator.
func (s *LineStream) ReadMessage() ([]byte, error) {
	for {
		var buf []byte
		tooLong := false
		for {
			chunk, err := s.r.ReadSlice('\n')
			if !tooLong {
				if len(buf)+len(chunk) > s.max+2 { // +2 for \r\n
					tooLong = true
					buf = nil
				} else {
					buf = append(buf, chunk...)
				}
			}
			if err == bufio.ErrBufferFull {
				continue
			}
			if err != nil {
				if err == io.EOF && len(buf) > 0 && !tooLong {
					// Final line without newline.
					line := bytes.TrimSpace(buf)
					if len(line) > 0 {
						return line, nil
					}
				}
				return nil, err
			}
			break
		}
		if tooLong {
			return nil, &TooLongError{Limit: s.max}
		}
		line := bytes.TrimSpace(buf)
		if len(line) == 0 {
			continue
		}
		return line, nil
	}
}

// WriteMessage writes b followed by '\n'. b must not contain raw newlines
// (encoding/json output never does).
func (s *LineStream) WriteMessage(b []byte) error {
	s.wmu.Lock()
	defer s.wmu.Unlock()
	buf := make([]byte, 0, len(b)+1)
	buf = append(buf, b...)
	buf = append(buf, '\n')
	_, err := s.w.Write(buf)
	return err
}

// Close closes the underlying closer, if any.
func (s *LineStream) Close() error {
	if s.closer != nil {
		return s.closer.Close()
	}
	return nil
}
