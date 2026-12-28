package host

import (
	"context"
	"errors"
	"strings"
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
	focus focusSource
}

// New connects to the compositor of this session.
func New() (Host, error) {
	f, err := newFocus()
	if err != nil {
		return nil, err
	}
	in := wayland.NewInput()
	in.Jump = true
	return &linux{in, f}, nil
}

func (h *linux) Focused() (int, error) { return h.focus.focused() }
func (h *linux) Click(ctx context.Context, p desktop.Point, n int) error {
	return h.in.Click(ctx, p, desktop.ButtonLeft, n)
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
func (h *linux) Move(ctx context.Context, p desktop.Point) error { return h.in.Move(ctx, p) }
func (h *linux) Scroll(ctx context.Context, p desktop.Point, lines int) error {
	return h.in.Scroll(ctx, p, 0, lines)
}
func (h *linux) ReleaseAll() error {
	ctx, cancel := context.WithTimeout(context.Background(), time.Second)
	defer cancel()
	return h.in.ReleaseAll(ctx)
}
func (h *linux) Close() { h.in.Close(); h.focus.close() }
