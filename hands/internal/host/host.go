// Package host is the door to the operating system: it moves the pointer, types, tells which window has the focus and watches what the
// person presses. Each system has its own file.
package host

import (
	"context"
	"iter"
	"time"

	"sayhop/hands/internal/desktop"
)

// Programs start to drag only if the button is down before the pointer moves, and what is under it needs a moment to say that it takes it.
const (
	holdBefore = 60 * time.Millisecond
	holdAfter  = 150 * time.Millisecond
)

// NoWindow is the focus when no window has it.
const NoWindow = -1

type Host interface {
	// Focused is the identifier of the window that has the focus, the same one that the agent uses.
	Focused() (int, error)
	Click(ctx context.Context, p desktop.Point, b desktop.Button, count int) error
	// Clicked tells if the last Click was delivered, even if something interrupted what came after.
	Clicked() bool
	Keys(ctx context.Context, keys []string) error
	SelectAll(ctx context.Context) error
	GoToEnd(ctx context.Context) error
	// Type writes in the field that has the focus. The first value tells if the text went in one piece.
	Type(ctx context.Context, text string) (bool, error)
	// Pointer is where the pointer is now. False when the system does not tell.
	Pointer(ctx context.Context) (desktop.Point, bool)
	// Move takes the pointer through each point, when it comes. Clicking and scrolling go to their place by themselves: this is the way there.
	Move(ctx context.Context, way iter.Seq[desktop.Point]) error
	// Drag presses the left button at from, goes through each point when it comes, and lets go at the last one. The button never stays down.
	Drag(ctx context.Context, from desktop.Point, way iter.Seq[desktop.Point]) error
	Scroll(ctx context.Context, p desktop.Point, lines int) error
	// ReleaseAll lets go of every key and button.
	ReleaseAll() error
	Close()
}

// Info is what changes between systems and the rest needs to know.
type Info struct {
	Esc, Allow int           // key codes
	Twins      map[int]int   // right key → the left one that does the same
	FocusEvery time.Duration // how often it is reasonable to ask for the focus
}
