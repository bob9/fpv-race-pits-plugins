// Package framering implements the fpv-race-pits video frame ring: a file-backed
// shared-memory ring buffer of raw video frames, written by the host and read
// zero-copy by video-processor plugins (any language: the layout below is the
// contract, see docs/plugins/PROTOCOL.md "Frame ring").
//
// Layout (all integers little-endian; offsets in bytes):
//
//	Header (HeaderSize = 4096 bytes)
//	  0  [8]byte magic "TSFRING1"
//	  8  u32 version (1)
//	 12  u32 headerSize (4096)
//	 16  u32 slotCount N
//	 20  u32 slotSize (bytes per slot, incl. 64-byte slot header; multiple of 4096)
//	 24  u32 width      default frame geometry
//	 28  u32 height
//	 32  u32 stride     bytes per row of plane 0
//	 36  u32 pixfmt     PixFmt code
//	 40  u32 fpsNum
//	 44  u32 fpsDen
//	 48  u32 flags      bit0 = writer closed
//	 52  u32 reserved
//	 56  u64 writeSeq   last committed frame sequence (0 = none yet)
//	 64..4095 reserved (zero)
//
//	Slot i at HeaderSize + i*slotSize; frame seq s (s >= 1) lives in slot s % N.
//	  0  u64 seqBegin   set to s before writing
//	  8  u64 seqEnd     set to s after writing
//	 16  i64 timestampNs  capture time, Unix ns (host wall clock)
//	 24  i64 ptsNs        stream presentation time, ns
//	 32  u32 width
//	 36  u32 height
//	 40  u32 stride
//	 44  u32 pixfmt
//	 48  u32 dataLen
//	 52..63 reserved
//	 64  pixel data (dataLen bytes; planes packed one after another)
//
// Write protocol (seqlock): store seqBegin=s; write metadata+pixels; store
// seqEnd=s; store header.writeSeq=s. Read protocol: s=writeSeq; check
// seqEnd==s; read/process pixels; then check seqBegin==s — if not, the slot
// was overwritten during the read and the result must be discarded. 8-byte
// fields are naturally aligned so readers may use atomic loads.
package framering

import (
	"encoding/binary"
	"errors"
	"fmt"
	"os"
	"sync/atomic"
	"time"
	"unsafe"
)

// Layout constants.
const (
	Magic          = "TSFRING1"
	Version        = 1
	HeaderSize     = 4096
	SlotHeaderSize = 64
	pageSize       = 4096
)

// Header offsets.
const (
	offMagic      = 0
	offVersion    = 8
	offHeaderSize = 12
	offSlotCount  = 16
	offSlotSize   = 20
	offWidth      = 24
	offHeight     = 28
	offStride     = 32
	offPixFmt     = 36
	offFPSNum     = 40
	offFPSDen     = 44
	offFlags      = 48
	offWriteSeq   = 56
)

// Slot header offsets.
const (
	soSeqBegin  = 0
	soSeqEnd    = 8
	soTimestamp = 16
	soPTS       = 24
	soWidth     = 32
	soHeight    = 36
	soStride    = 40
	soPixFmt    = 44
	soDataLen   = 48
)

// FlagClosed is set when the writer has finished.
const FlagClosed = 1

// PixFmt identifies a pixel layout.
type PixFmt uint32

// Pixel formats. Names match ffmpeg's pix_fmt names.
const (
	PixUnknown PixFmt = 0
	PixGray8   PixFmt = 1 // "gray"
	PixRGB24   PixFmt = 2 // "rgb24"
	PixBGR24   PixFmt = 3 // "bgr24" (OpenCV default)
	PixRGBA    PixFmt = 4 // "rgba"
	PixBGRA    PixFmt = 5 // "bgra"
	PixNV12    PixFmt = 6 // "nv12"
	PixYUV420P PixFmt = 7 // "yuv420p"
)

var pixNames = map[PixFmt]string{PixGray8: "gray", PixRGB24: "rgb24", PixBGR24: "bgr24",
	PixRGBA: "rgba", PixBGRA: "bgra", PixNV12: "nv12", PixYUV420P: "yuv420p"}

func (p PixFmt) String() string {
	if s, ok := pixNames[p]; ok {
		return s
	}
	return fmt.Sprintf("pixfmt(%d)", uint32(p))
}

// ParsePixFmt maps an ffmpeg-style name to a PixFmt.
func ParsePixFmt(s string) PixFmt {
	for k, v := range pixNames {
		if v == s {
			return k
		}
	}
	return PixUnknown
}

// BytesPerPixel of plane 0 (0 for planar/unknown formats).
func (p PixFmt) BytesPerPixel() int {
	switch p {
	case PixGray8, PixNV12, PixYUV420P:
		return 1
	case PixRGB24, PixBGR24:
		return 3
	case PixRGBA, PixBGRA:
		return 4
	}
	return 0
}

// FrameSize returns the bytes needed for one frame (all planes).
func (p PixFmt) FrameSize(width, height, stride int) int {
	if stride <= 0 {
		stride = width * p.BytesPerPixel()
	}
	switch p {
	case PixNV12, PixYUV420P:
		return stride*height + stride*((height+1)/2) // luma + chroma (half height, full stride)
	}
	return stride * height
}

// Config describes a ring to create.
type Config struct {
	Width, Height  int
	Stride         int // 0 = width*bpp
	PixFmt         PixFmt
	Slots          int // default 4
	FPSNum, FPSDen int
	// MaxFrameBytes reserves room per slot (0 = FrameSize of the geometry).
	MaxFrameBytes int
}

// Header is the decoded ring header.
type Header struct {
	Version        int
	SlotCount      int
	SlotSize       int
	Width, Height  int
	Stride         int
	PixFmt         PixFmt
	FPSNum, FPSDen int
	Closed         bool
	WriteSeq       uint64
}

// Frame is the metadata of one frame.
type Frame struct {
	Seq       uint64
	Slot      int
	Timestamp time.Time
	PTS       time.Duration
	Width     int
	Height    int
	Stride    int
	PixFmt    PixFmt
}

// Errors.
var (
	ErrNotReady    = errors.New("framering: frame not written yet")
	ErrOverwritten = errors.New("framering: frame overwritten")
	ErrBadRing     = errors.New("framering: not a frame ring")
	ErrTooLarge    = errors.New("framering: frame larger than slot")
)

type ring struct {
	f   *os.File
	mem []byte
	m   mapping
}

func (r *ring) u32(off int) uint32       { return binary.LittleEndian.Uint32(r.mem[off:]) }
func (r *ring) putU32(off int, v uint32) { binary.LittleEndian.PutUint32(r.mem[off:], v) }
func (r *ring) a64(off int) *uint64      { return (*uint64)(unsafe.Pointer(&r.mem[off])) }

// Note: atomic access to little-endian fields via *uint64 is correct on
// little-endian CPUs (amd64, arm64 — every platform we ship).

func (r *ring) header() Header {
	return Header{
		Version:   int(r.u32(offVersion)),
		SlotCount: int(r.u32(offSlotCount)),
		SlotSize:  int(r.u32(offSlotSize)),
		Width:     int(r.u32(offWidth)),
		Height:    int(r.u32(offHeight)),
		Stride:    int(r.u32(offStride)),
		PixFmt:    PixFmt(r.u32(offPixFmt)),
		FPSNum:    int(r.u32(offFPSNum)),
		FPSDen:    int(r.u32(offFPSDen)),
		Closed:    atomic.LoadUint32((*uint32)(unsafe.Pointer(&r.mem[offFlags])))&FlagClosed != 0,
		WriteSeq:  atomic.LoadUint64(r.a64(offWriteSeq)),
	}
}

func (r *ring) close() error {
	var err error
	if r.mem != nil {
		err = r.m.unmap(r.mem)
		r.mem = nil
	}
	if r.f != nil {
		if cerr := r.f.Close(); err == nil {
			err = cerr
		}
	}
	return err
}

// Writer produces frames.
type Writer struct {
	ring
	slots, slotSize int
	seq             uint64
}

// Create makes (or truncates) a ring file at path and maps it.
func Create(path string, cfg Config) (*Writer, error) {
	if cfg.Slots <= 0 {
		cfg.Slots = 4
	}
	if cfg.Stride <= 0 {
		cfg.Stride = cfg.Width * cfg.PixFmt.BytesPerPixel()
	}
	if cfg.Width <= 0 || cfg.Height <= 0 || cfg.PixFmt == PixUnknown {
		return nil, fmt.Errorf("framering: invalid geometry %dx%d %v", cfg.Width, cfg.Height, cfg.PixFmt)
	}
	maxBytes := cfg.MaxFrameBytes
	if maxBytes <= 0 {
		maxBytes = cfg.PixFmt.FrameSize(cfg.Width, cfg.Height, cfg.Stride)
	}
	slotSize := (SlotHeaderSize + maxBytes + pageSize - 1) / pageSize * pageSize
	total := int64(HeaderSize) + int64(slotSize)*int64(cfg.Slots)
	f, err := os.OpenFile(path, os.O_RDWR|os.O_CREATE|os.O_TRUNC, 0o600)
	if err != nil {
		return nil, err
	}
	if err := f.Truncate(total); err != nil {
		f.Close()
		return nil, err
	}
	w := &Writer{slots: cfg.Slots, slotSize: slotSize}
	w.f = f
	if w.mem, err = w.m.mmap(f, int(total), true); err != nil {
		f.Close()
		return nil, err
	}
	copy(w.mem[offMagic:], Magic)
	w.putU32(offVersion, Version)
	w.putU32(offHeaderSize, HeaderSize)
	w.putU32(offSlotCount, uint32(cfg.Slots))
	w.putU32(offSlotSize, uint32(slotSize))
	w.putU32(offWidth, uint32(cfg.Width))
	w.putU32(offHeight, uint32(cfg.Height))
	w.putU32(offStride, uint32(cfg.Stride))
	w.putU32(offPixFmt, uint32(cfg.PixFmt))
	w.putU32(offFPSNum, uint32(cfg.FPSNum))
	w.putU32(offFPSDen, uint32(cfg.FPSDen))
	return w, nil
}

// Write stores one frame and returns its sequence number and slot. Zero
// fields in meta default to the ring geometry / now.
func (w *Writer) Write(meta Frame, data []byte) (uint64, int, error) {
	if len(data) > w.slotSize-SlotHeaderSize {
		return 0, 0, ErrTooLarge
	}
	h := w.header()
	if meta.Width == 0 {
		meta.Width, meta.Height, meta.Stride, meta.PixFmt = h.Width, h.Height, h.Stride, h.PixFmt
	}
	if meta.Timestamp.IsZero() {
		meta.Timestamp = time.Now()
	}
	w.seq++
	s := w.seq
	slot := int(s % uint64(w.slots))
	base := HeaderSize + slot*w.slotSize
	atomic.StoreUint64(w.a64(base+soSeqBegin), s)
	binary.LittleEndian.PutUint64(w.mem[base+soTimestamp:], uint64(meta.Timestamp.UnixNano()))
	binary.LittleEndian.PutUint64(w.mem[base+soPTS:], uint64(meta.PTS))
	w.putU32(base+soWidth, uint32(meta.Width))
	w.putU32(base+soHeight, uint32(meta.Height))
	w.putU32(base+soStride, uint32(meta.Stride))
	w.putU32(base+soPixFmt, uint32(meta.PixFmt))
	w.putU32(base+soDataLen, uint32(len(data)))
	copy(w.mem[base+SlotHeaderSize:], data)
	atomic.StoreUint64(w.a64(base+soSeqEnd), s)
	atomic.StoreUint64(w.a64(offWriteSeq), s)
	return s, slot, nil
}

// Header returns the current header.
func (w *Writer) Header() Header { return w.header() }

// Close marks the ring closed and unmaps it. The file is left for readers;
// the host deletes it when the stream ends.
func (w *Writer) Close() error {
	if w.mem != nil {
		p := (*uint32)(unsafe.Pointer(&w.mem[offFlags]))
		atomic.StoreUint32(p, atomic.LoadUint32(p)|FlagClosed)
	}
	return w.close()
}

// Reader consumes frames.
type Reader struct {
	ring
	slots, slotSize int
}

// Open maps an existing ring read-only.
func Open(path string) (*Reader, error) {
	f, err := os.Open(path)
	if err != nil {
		return nil, err
	}
	st, err := f.Stat()
	if err != nil {
		f.Close()
		return nil, err
	}
	if st.Size() < HeaderSize {
		f.Close()
		return nil, ErrBadRing
	}
	r := &Reader{}
	r.f = f
	if r.mem, err = r.m.mmap(f, int(st.Size()), false); err != nil {
		f.Close()
		return nil, err
	}
	if string(r.mem[:8]) != Magic || r.u32(offVersion) != Version {
		r.close()
		return nil, ErrBadRing
	}
	r.slots = int(r.u32(offSlotCount))
	r.slotSize = int(r.u32(offSlotSize))
	if r.slots <= 0 || HeaderSize+r.slots*r.slotSize > len(r.mem) {
		r.close()
		return nil, ErrBadRing
	}
	return r, nil
}

// Header returns the current header.
func (r *Reader) Header() Header { return r.header() }

// Latest returns the newest committed sequence (0 = none).
func (r *Reader) Latest() uint64 { return atomic.LoadUint64(r.a64(offWriteSeq)) }

// View returns frame seq's metadata and a zero-copy view of its pixels plus a
// validate func that reports whether the data was still intact after use.
func (r *Reader) View(seq uint64) (Frame, []byte, func() bool, error) {
	if seq == 0 || seq > r.Latest() {
		return Frame{}, nil, nil, ErrNotReady
	}
	slot := int(seq % uint64(r.slots))
	base := HeaderSize + slot*r.slotSize
	end := atomic.LoadUint64(r.a64(base + soSeqEnd))
	if end != seq {
		return Frame{}, nil, nil, ErrOverwritten
	}
	n := int(r.u32(base + soDataLen))
	if n > r.slotSize-SlotHeaderSize {
		return Frame{}, nil, nil, ErrBadRing
	}
	fr := Frame{
		Seq:       seq,
		Slot:      slot,
		Timestamp: time.Unix(0, int64(binary.LittleEndian.Uint64(r.mem[base+soTimestamp:]))),
		PTS:       time.Duration(binary.LittleEndian.Uint64(r.mem[base+soPTS:])),
		Width:     int(r.u32(base + soWidth)),
		Height:    int(r.u32(base + soHeight)),
		Stride:    int(r.u32(base + soStride)),
		PixFmt:    PixFmt(r.u32(base + soPixFmt)),
	}
	data := r.mem[base+SlotHeaderSize : base+SlotHeaderSize+n]
	valid := func() bool { return atomic.LoadUint64(r.a64(base+soSeqBegin)) == seq }
	if !valid() {
		return Frame{}, nil, nil, ErrOverwritten
	}
	return fr, data, valid, nil
}

// Read copies frame seq into dst (grown as needed) and verifies it was not
// overwritten during the copy.
func (r *Reader) Read(seq uint64, dst []byte) (Frame, []byte, error) {
	fr, data, valid, err := r.View(seq)
	if err != nil {
		return fr, dst, err
	}
	dst = append(dst[:0], data...)
	if !valid() {
		return Frame{}, dst[:0], ErrOverwritten
	}
	return fr, dst, nil
}

// Close unmaps the ring.
func (r *Reader) Close() error { return r.close() }
