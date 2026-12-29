package host

/*
#cgo CFLAGS: -fobjc-arc -mmacosx-version-min=15.0 -Wno-deprecated-declarations
#cgo LDFLAGS: -mmacosx-version-min=15.0 -framework AVFoundation -framework AppKit -framework ApplicationServices -framework AudioToolbox -framework Carbon
#include <stdlib.h>
#include "host_darwin.h"
*/
import "C"

import (
	"context"
	"encoding/json"
	"errors"
	"flag"
	"fmt"
	"iter"
	"os"
	"runtime"
	"time"
	"unicode/utf16"
	"unsafe"

	"sayhop/hands/internal/desktop"
)

const (
	cmd   = 0x100000
	shift = 0x020000
	alt   = 0x080000
	ctrl  = 0x040000
	pad   = 0x200000 // real arrow keys carry these two
	fn    = 0x800000

	pressTime = 12 * time.Millisecond // a program may miss a press that lasts nothing
	piece     = 20                    // UTF-16 units that one keyboard event carries
)

var modifiers = map[string]uint64{"cmd": cmd, "shift": shift, "alt": alt, "ctrl": ctrl}

// Keys that are in the same place in every layout.
var fixed = map[string]key{
	"enter": {36, 0}, "tab": {48, 0}, "space": {49, 0}, "backspace": {51, 0}, "escape": {53, 0}, "delete": {117, fn},
	"left": {123, pad | fn}, "right": {124, pad | fn}, "down": {125, pad | fn}, "up": {126, pad | fn},
	"home": {115, fn}, "end": {119, fn}, "pageup": {116, fn}, "pagedown": {121, fn},
}

type key struct {
	code  uint16
	flags uint64
}

func About() Info { // virtual key codes; 54 is Right Command
	return Info{Esc: 53, Allow: 54, Twins: map[int]int{62: 59, 61: 58, 54: 55, 60: 56}, FocusEvery: 30 * time.Millisecond}
}

// Modes adds the options that only exist on this system.
func Modes() func() bool {
	record := flag.Bool("microfono", false, "writes the microphone to stdout: raw, 16 bits, 24 kHz, mono")
	device := flag.String("dispositivo", "", "UID of the microphone; empty = the one chosen in the settings of the system")
	permissions := flag.String("permisos", "", "«ver» prints which permissions macOS has given; «pedir» asks for the missing ones first")
	return func() bool {
		switch {
		case *record:
			d := C.CString(*device)
			defer C.free(unsafe.Pointer(d))
			fmt.Fprintln(os.Stderr, "microphone: error", C.sh_record(d)) // it only returns when it fails
			os.Exit(1)
		case *permissions != "":
			var ax, screen, input C.bool
			var mic C.int
			C.sh_permissions(C.bool(*permissions == "pedir"), &ax, &screen, &input, &mic)
			_ = json.NewEncoder(os.Stdout).Encode(map[string]any{"accesibilidad": bool(ax), "pantalla": bool(screen), "teclado": bool(input), "microfono": int(mic)})
		default:
			return false
		}
		return true
	}
}

type mac struct {
	letters map[string]key // where each character is in the layout of this keyboard
	clicked bool
}

func New() (Host, error) {
	m := &mac{letters: map[string]key{}}
	for _, c := range "abcdefghijklmnopqrstuvwxyz0123456789[]" { // must run on the first thread
		if code := C.sh_code_for(C.uint16_t(c)); code >= 0 {
			m.letters[string(c)] = key{uint16(code), 0}
		}
	}
	return m, nil
}

func (m *mac) Focused() (int, error) { return int(C.sh_focused()), nil }
func (m *mac) Clicked() bool         { return m.clicked }
func (m *mac) Close()                {}

func wait(ctx context.Context, d time.Duration) error {
	select {
	case <-ctx.Done():
		return context.Cause(ctx)
	case <-time.After(d):
		return nil
	}
}

func (m *mac) point(ctx context.Context, p desktop.Point) error {
	if !p.Finite() {
		return errors.New("that point does not exist")
	}
	// Menus and lists react to the pointer before the click. The first move only tells a program that the
	// pointer came in; it takes a second one, as from a real hand, to tell it where it is.
	C.sh_move(C.double(p.X-1), C.double(p.Y))
	if err := wait(ctx, pressTime); err != nil {
		return err
	}
	C.sh_move(C.double(p.X), C.double(p.Y))
	return wait(ctx, pressTime)
}

func (m *mac) Pointer(context.Context) (desktop.Point, bool) {
	var x, y C.double
	ok := C.sh_pointer(&x, &y)
	return desktop.Point{X: float64(x), Y: float64(y)}, bool(ok)
}

func (m *mac) Move(_ context.Context, way iter.Seq[desktop.Point]) error {
	for p := range way {
		if !p.Finite() {
			return errors.New("that point does not exist")
		}
		C.sh_move(C.double(p.X), C.double(p.Y))
	}
	return nil
}

func (m *mac) Click(ctx context.Context, p desktop.Point, b desktop.Button, count int) error {
	m.clicked = false
	if err := m.point(ctx, p); err != nil {
		return err
	}
	x, y, right := C.double(p.X), C.double(p.Y), C.bool(b == desktop.ButtonRight)
	for i := 1; i <= count; i++ {
		C.sh_button(x, y, right, 1, C.int(i))
		time.Sleep(pressTime) // not interruptible: the button must never stay down
		C.sh_button(x, y, right, 0, C.int(i))
		m.clicked = true
		if err := wait(ctx, 3*pressTime); err != nil {
			return err
		}
	}
	return nil
}

func (m *mac) Drag(ctx context.Context, from desktop.Point, way iter.Seq[desktop.Point]) error {
	if err := m.point(ctx, from); err != nil {
		return err
	}
	at := from
	C.sh_button(C.double(at.X), C.double(at.Y), false, 1, 1)
	defer func() { C.sh_button(C.double(at.X), C.double(at.Y), false, 0, 1) }()
	time.Sleep(holdBefore)
	for p := range way {
		if p.Finite() {
			at = p
			C.sh_drag(C.double(at.X), C.double(at.Y))
		}
	}
	time.Sleep(holdAfter)
	return nil
}

func (m *mac) Scroll(ctx context.Context, p desktop.Point, lines int) error {
	if err := m.point(ctx, p); err != nil {
		return err
	}
	step := 1
	if lines < 0 {
		step, lines = -1, -lines
	}
	for range lines {
		C.sh_scroll(C.int(3 * step))
		if err := wait(ctx, pressTime); err != nil {
			return err
		}
	}
	return nil
}

func (m *mac) Keys(ctx context.Context, names []string) error {
	var flags uint64
	k, found := key{}, false
	for _, n := range names {
		if f, ok := modifiers[n]; ok {
			flags |= f
		} else if k, found = fixed[n]; !found {
			if k, found = m.letters[n]; !found {
				return fmt.Errorf("unknown key %q", n)
			}
		}
	}
	if !found {
		return errors.New("it does not say which key")
	}
	return m.press(ctx, k.code, flags|k.flags)
}

func (m *mac) press(ctx context.Context, code uint16, flags uint64) error {
	C.sh_key(C.uint16_t(code), C.uint64_t(flags), 1)
	time.Sleep(pressTime)
	C.sh_key(C.uint16_t(code), C.uint64_t(flags), 0)
	return wait(ctx, pressTime)
}

func (m *mac) SelectAll(ctx context.Context) error { return m.Keys(ctx, []string{"cmd", "a"}) }
func (m *mac) GoToEnd(ctx context.Context) error   { return m.Keys(ctx, []string{"cmd", "down"}) }

func (m *mac) Type(ctx context.Context, text string) (bool, error) {
	if bool(C.sh_secure_input()) {
		return false, errors.New("there is a password field in front")
	}
	for _, units := range pieces(text) {
		C.sh_text((*C.uint16_t)(unsafe.Pointer(&units[0])), C.int(len(units)))
		if err := wait(ctx, pressTime); err != nil {
			return false, err
		}
	}
	return true, nil
}

// pieces cuts the text for the keyboard events without splitting a character in two.
func pieces(text string) (out [][]uint16) {
	var now []uint16
	for _, r := range text {
		u := utf16.Encode([]rune{r})
		if len(now)+len(u) > piece {
			out, now = append(out, now), nil
		}
		now = append(now, u...)
	}
	if len(now) > 0 {
		out = append(out, now)
	}
	return out
}

// ReleaseAll has nothing to do: every press here ends before anything can interrupt it.
func (m *mac) ReleaseAll() error { return nil }

var onKey func(code int, down bool)

//export goKey
func goKey(code, down C.int) { onKey(int(code), down != 0) }

// Watch calls key for every key or mouse button of the person. It only sees codes and never keeps them.
func Watch(key func(code int, down bool)) error {
	onKey = key
	refused := make(chan struct{})
	go func() {
		runtime.LockOSThread() // the run loop belongs to this thread
		C.sh_watch()
		close(refused)
	}()
	select {
	case <-refused:
		return errors.New("macOS does not let Sayhop see the keyboard: allow it in System Settings › Privacy & Security › Accessibility")
	case <-time.After(300 * time.Millisecond):
		return nil
	}
}

// VirtualKey does not exist on macOS: the tests simulate the key inside the program.
type VirtualKey struct{}

func NewVirtualKey(int) (*VirtualKey, error) { return nil, errors.New("solo existe en Linux") }
func (*VirtualKey) Press(bool)               {}
func (*VirtualKey) Close()                   {}
