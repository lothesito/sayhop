package host

import (
	"context"
	"errors"
	"iter"
	"strings"
	"sync"
	"time"

	"sayhop/hands/internal/desktop"
	"sayhop/hands/internal/desktop/wayland"
)

// Without an input method, symbols may come out as another key of the physical layout: better not to write them.
const plain = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789 .,"

func About() Info { // evdev codes; 97 is Right Ctrl. AltGr is not here: it writes other letters
	return Info{Esc: 1, Allow: 97, Twins: map[int]int{97: 29, 54: 42, 126: 125}, FocusEvery: 10 * time.Millisecond}
}

// Modes adds the options that only exist on this system.
func Modes() func() bool { return func() bool { return false } }

type linux struct {
	in    *wayland.Input
	mu    sync.Mutex // the focus is asked while an action goes on, and by the action too
	focus focusSource
	over  int // the window that had the focus when we last moved the pointer
}

// New connects to the compositor of this session.
func New() (Host, error) {
	f, err := newFocus()
	if err != nil {
		return nil, err
	}
	in := wayland.NewInput()
	in.Jump = true
	return &linux{in: in, focus: f, over: NoWindow}, nil
}

func (h *linux) Focused() (int, error) {
	h.mu.Lock()
	defer h.mu.Unlock()
	return h.focus.focused()
}
func (h *linux) Click(ctx context.Context, p desktop.Point, b desktop.Button, n int) error {
	return h.in.Click(ctx, p, b, n)
}
func (h *linux) Drag(ctx context.Context, from desktop.Point, way iter.Seq[desktop.Point]) error {
	return h.in.Drag(ctx, from, way, holdBefore, holdAfter)
}
func (h *linux) Clicked() bool                                 { return h.in.Clicked }
func (h *linux) Keys(ctx context.Context, keys []string) error { return h.in.Keys(ctx, keys) }
func (h *linux) SelectAll(ctx context.Context) error           { return h.Keys(ctx, []string{"ctrl", "a"}) }
func (h *linux) GoToEnd(ctx context.Context) error             { return h.Keys(ctx, []string{"ctrl", "end"}) }
func (h *linux) Type(ctx context.Context, text string) (bool, error) {
	whole, err := h.in.WaitIM(ctx, 400*time.Millisecond)
	if err != nil {
		return false, err
	}
	if !whole && strings.Trim(text, plain) != "" {
		return false, errors.New("el campo no acepta texto con símbolos")
	}
	return whole, h.in.Type(ctx, text)
}

// Pointer trusts the last place we left it in, unless the person moved the mouse or another window took the focus, as some compositors take the
// pointer there. Asking the compositor covers the screen for an instant, and that could close an open menu.
func (h *linux) Pointer(ctx context.Context) (desktop.Point, bool) {
	id, _ := h.Focused()
	if at, ok := h.in.Cursor(); ok && !personMoved.Swap(false) && id == h.over {
		return at, true
	}
	h.over = id
	return wayland.Locate(ctx)
}
func (h *linux) Move(ctx context.Context, way iter.Seq[desktop.Point]) error {
	h.over, _ = h.Focused()
	return h.in.Follow(ctx, way)
}
func (h *linux) Scroll(ctx context.Context, p desktop.Point, lines int) error {
	return h.in.Scroll(ctx, p, 0, lines)
}
func (h *linux) ReleaseAll() error {
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	return h.in.ReleaseAll(ctx)
}
func (h *linux) Close() { h.in.Close(); h.focus.close() }
