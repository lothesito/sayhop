package host

import (
	"encoding/binary"
	"os"
	"path/filepath"
	"strings"
	"sync/atomic"
	"syscall"
	"time"
	"unsafe"
)

const (
	eventSize = 24
	evKey     = 1
	evRel     = 2 // a mouse that moves
	evAbs     = 3 // a finger on a touchpad
)

// personMoved says that the pointer may not be where we left it.
var personMoved atomic.Bool

// Watch calls key for every key or mouse button of the person. It only sees codes and never keeps them.
func Watch(key func(code int, down bool)) error {
	devices, _ := filepath.Glob("/dev/input/event*")
	for _, d := range devices {
		if name, _ := os.ReadFile("/sys/class/input/" + filepath.Base(d) + "/device/name"); !strings.HasPrefix(string(name), "ydotoold") {
			go watchDevice(d, key)
		}
	}
	return nil
}

func watchDevice(path string, key func(int, bool)) {
	f, err := os.Open(path)
	if err != nil {
		return
	}
	defer f.Close()
	b := make([]byte, eventSize*64)
	for {
		n, err := f.Read(b)
		if err != nil {
			return
		}
		for i := 0; i+eventSize <= n; i += eventSize {
			kind, code, value := binary.LittleEndian.Uint16(b[i+16:]), binary.LittleEndian.Uint16(b[i+18:]), binary.LittleEndian.Uint32(b[i+20:])
			if kind == evRel || kind == evAbs {
				personMoved.Store(true)
			}
			if kind == evKey && value < 2 { // 2 is a key that repeats
				key(int(code), value == 1)
			}
		}
	}
}

// VirtualKey is a keyboard with one key, for tests.
type VirtualKey struct {
	f    *os.File
	code int
}

func ioctl(fd uintptr, req uint, arg uintptr) error {
	if _, _, e := syscall.Syscall(syscall.SYS_IOCTL, fd, uintptr(req), arg); e != 0 {
		return e
	}
	return nil
}

func NewVirtualKey(code int) (*VirtualKey, error) {
	f, err := os.OpenFile("/dev/uinput", os.O_WRONLY|syscall.O_NONBLOCK, 0)
	if err != nil {
		return nil, err
	}
	var setup [92]byte
	binary.LittleEndian.PutUint16(setup[0:], 3)
	copy(setup[8:], "sayhop test key")
	for _, x := range []struct {
		req uint
		arg uintptr
	}{{0x40045564, evKey}, {0x40045565, uintptr(code)}, {0x405c5503, uintptr(unsafe.Pointer(&setup))}, {0x5501, 0}} { // set event, set key, setup, create
		if err := ioctl(f.Fd(), x.req, x.arg); err != nil {
			f.Close()
			return nil, err
		}
	}
	time.Sleep(500 * time.Millisecond) // the compositor takes a moment to notice it
	return &VirtualKey{f, code}, nil
}

func (k *VirtualKey) Press(down bool) {
	var b [2 * eventSize]byte // the key, and the end of the report
	binary.LittleEndian.PutUint16(b[16:], evKey)
	binary.LittleEndian.PutUint16(b[18:], uint16(k.code))
	if down {
		binary.LittleEndian.PutUint32(b[20:], 1)
	}
	_, _ = k.f.Write(b[:])
}

func (k *VirtualKey) Close() { _ = ioctl(k.f.Fd(), 0x5502, 0); k.f.Close() }
