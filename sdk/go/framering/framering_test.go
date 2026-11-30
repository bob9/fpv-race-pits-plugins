package framering

import (
	"bytes"
	"errors"
	"path/filepath"
	"testing"
	"time"
)

func TestWriteRead(t *testing.T) {
	path := filepath.Join(t.TempDir(), "cam0.ring")
	w, err := Create(path, Config{Width: 64, Height: 48, PixFmt: PixBGR24, Slots: 3, FPSNum: 30, FPSDen: 1})
	if err != nil {
		t.Fatal(err)
	}
	r, err := Open(path)
	if err != nil {
		t.Fatal(err)
	}
	defer r.Close()
	h := r.Header()
	if h.Width != 64 || h.Height != 48 || h.Stride != 192 || h.PixFmt != PixBGR24 || h.SlotCount != 3 || h.SlotSize%4096 != 0 {
		t.Fatalf("header %+v", h)
	}
	if _, _, err := r.Read(1, nil); !errors.Is(err, ErrNotReady) {
		t.Fatalf("want not ready, got %v", err)
	}
	frame := func(i int) []byte { return bytes.Repeat([]byte{byte(i)}, 64*48*3) }
	ts := time.Unix(1700000000, 123)
	for i := 1; i <= 5; i++ {
		seq, slot, err := w.Write(Frame{Timestamp: ts, PTS: time.Duration(i) * time.Millisecond}, frame(i))
		if err != nil || seq != uint64(i) || slot != i%3 {
			t.Fatalf("write %d: seq %d slot %d err %v", i, seq, slot, err)
		}
	}
	if r.Latest() != 5 {
		t.Fatalf("latest %d", r.Latest())
	}
	fr, data, err := r.Read(5, nil)
	if err != nil || !bytes.Equal(data, frame(5)) || fr.PTS != 5*time.Millisecond || !fr.Timestamp.Equal(ts) || fr.Width != 64 {
		t.Fatalf("read 5: %+v err %v", fr, err)
	}
	if _, _, err := r.Read(2, nil); !errors.Is(err, ErrOverwritten) {
		t.Fatalf("seq 2 should be overwritten (slot reused by 5), got %v", err)
	}
	if _, _, err := w.Write(Frame{}, make([]byte, 1<<20)); !errors.Is(err, ErrTooLarge) {
		t.Fatalf("want too large, got %v", err)
	}
	w.Close()
	if !r.Header().Closed {
		t.Fatal("closed flag not visible")
	}
}

func TestPixFmt(t *testing.T) {
	if ParsePixFmt("nv12") != PixNV12 || PixNV12.FrameSize(4, 4, 0) != 24 || PixRGBA.FrameSize(2, 2, 0) != 16 {
		t.Fatal("pixfmt helpers")
	}
}
