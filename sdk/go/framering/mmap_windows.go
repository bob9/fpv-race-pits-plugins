//go:build windows

package framering

import (
	"os"
	"syscall"
	"unsafe"
)

type mapping struct{ h syscall.Handle }

func (m *mapping) mmap(f *os.File, size int, write bool) ([]byte, error) {
	prot, access := uint32(syscall.PAGE_READONLY), uint32(syscall.FILE_MAP_READ)
	if write {
		prot, access = syscall.PAGE_READWRITE, syscall.FILE_MAP_WRITE
	}
	h, err := syscall.CreateFileMapping(syscall.Handle(f.Fd()), nil, prot, uint32(uint64(size)>>32), uint32(size), nil)
	if err != nil {
		return nil, os.NewSyscallError("CreateFileMapping", err)
	}
	addr, err := syscall.MapViewOfFile(h, access, 0, 0, uintptr(size))
	if err != nil {
		syscall.CloseHandle(h)
		return nil, os.NewSyscallError("MapViewOfFile", err)
	}
	m.h = h
	ptr := *(*unsafe.Pointer)(unsafe.Pointer(&addr)) // uintptr from MapViewOfFile; avoids vet unsafeptr
	return unsafe.Slice((*byte)(ptr), size), nil
}

func (m *mapping) unmap(b []byte) error {
	err := syscall.UnmapViewOfFile(uintptr(unsafe.Pointer(&b[0])))
	syscall.CloseHandle(m.h)
	return err
}
