//go:build unix

package framering

import (
	"os"
	"syscall"
)

type mapping struct{}

func (mapping) mmap(f *os.File, size int, write bool) ([]byte, error) {
	prot := syscall.PROT_READ
	if write {
		prot |= syscall.PROT_WRITE
	}
	return syscall.Mmap(int(f.Fd()), 0, size, prot, syscall.MAP_SHARED)
}

func (mapping) unmap(b []byte) error { return syscall.Munmap(b) }
