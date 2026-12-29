// Package action carries out one order at a time, only on the window that the agent chose, and stops if the focus leaves it.
package action

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"time"

	"sayhop/hands/internal/desktop"
	"sayhop/hands/internal/glide"
	"sayhop/hands/internal/host"
	"sayhop/hands/internal/person"
	"sayhop/hands/internal/protocol"
)

// Text and keys reach a program by different ways: without a pause the text can arrive first.
const settle = 80 * time.Millisecond

var errWindow = errors.New("another window came to the front")

type Runner struct {
	Host   host.Host
	Person *person.Person
	Every  time.Duration // between two looks at the focus
	window int
}

// Do carries out an order and returns the answer for the agent.
func (r *Runner) Do(o protocol.Order) protocol.Fields {
	start := time.Now()
	var err error
	f := protocol.Fields{}
	switch o.Op {
	case "ventana":
		r.window = o.ID
	case "soltar":
		err = r.Host.ReleaseAll()
	case "permiso":
		f["si"] = r.Person.Ask(time.Duration(o.Seg * float64(time.Second)))
	default:
		if err = r.act(o, f); err != nil {
			_ = r.Host.ReleaseAll()
		}
	}
	f["ok"], f["ms"] = err == nil, float64(time.Since(start).Microseconds())/1000
	if err != nil {
		f["err"] = err.Error()
	}
	return f
}

func (r *Runner) act(o protocol.Order, f protocol.Fields) error {
	if id, err := r.Host.Focused(); err != nil || id != r.window || r.window == 0 {
		return fmt.Errorf("the window in front is not the allowed one (%v)", err)
	}
	ctx, cancel, end := r.Person.Begin()
	defer end()
	defer r.watch(ctx, cancel)()
	err := r.perform(ctx, o, f)
	if why := context.Cause(ctx); why != nil {
		if why == errWindow && o.Op == "clic" && r.Host.Clicked() {
			return nil // the click was delivered: opening or closing a window may be just what it does
		}
		return why
	}
	return err
}

// watch cancels the action when the focus leaves the window. Call what it returns to stop watching.
func (r *Runner) watch(ctx context.Context, cancel context.CancelCauseFunc) func() {
	done := make(chan struct{})
	var wg sync.WaitGroup
	wg.Go(func() {
		for {
			select {
			case <-done:
				return
			case <-time.After(r.Every):
				if id, err := r.Host.Focused(); err != nil || id != r.window {
					cancel(errWindow)
					return
				}
			}
		}
	})
	return func() { close(done); wg.Wait() }
}

func (r *Runner) perform(ctx context.Context, o protocol.Order, f protocol.Fields) error {
	p := desktop.Point{X: o.X, Y: o.Y}
	if o.Op == "arrastrar" && len(o.Hasta) != 2 {
		return errors.New("it does not say where to drag to")
	}
	switch o.Op {
	case "clic", "arrastrar", "mover", "scroll", "texto":
		if o.Aqui {
			break
		}
		if err := r.travel(ctx, p, o, f); err != nil {
			return err
		}
	}
	switch o.Op {
	case "clic":
		return r.Host.Click(ctx, p, button(o.Boton), max(1, o.N))
	case "arrastrar":
		return r.drag(ctx, p, desktop.Point{X: o.Hasta[0], Y: o.Hasta[1]})
	case "texto":
		return r.write(ctx, p, o, f)
	case "tecla":
		return r.Host.Keys(ctx, o.Teclas)
	case "mover":
		return nil // it is there
	case "scroll":
		return r.Host.Scroll(ctx, p, o.Dy)
	}
	return fmt.Errorf("orden desconocida %q", o.Op)
}

// travel takes the pointer to the target as a hand would. A person can follow it and stop it before the click.
func (r *Runner) travel(ctx context.Context, to desktop.Point, o protocol.Order, f protocol.Fields) error {
	from, known := r.Host.Pointer(ctx)
	if known {
		f["desde"] = []float64{from.X, from.Y}
	}
	if !known || o.Salta {
		from = to
	}
	if w := o.Ventana; len(w) == 4 {
		from.X, from.Y = min(max(from.X, w[0]+1), w[0]+w[2]-1), min(max(from.Y, w[1]+1), w[1]+w[3]-1)
	}
	if err := r.Host.Move(ctx, glide.To(from, to, o.Menu).Steps(ctx)); err != nil {
		return err
	}
	return context.Cause(ctx)
}

func button(name string) desktop.Button {
	if name == "derecho" {
		return desktop.ButtonRight
	}
	return desktop.ButtonLeft
}

// drag goes back to where it began before letting go if something stops it: nothing lands half way.
func (r *Runner) drag(ctx context.Context, from, to desktop.Point) error {
	way := func(yield func(desktop.Point) bool) {
		for p := range glide.To(from, to, nil).Steps(ctx) {
			if !yield(p) {
				return
			}
		}
		if ctx.Err() != nil {
			yield(from)
		}
	}
	return r.Host.Drag(context.WithoutCancel(ctx), from, way)
}

func (r *Runner) write(ctx context.Context, p desktop.Point, o protocol.Order, f protocol.Fields) error {
	if !o.Aqui {
		if err := r.Host.Click(ctx, p, desktop.ButtonLeft, 1); err != nil {
			return err
		}
	}
	place := r.Host.GoToEnd
	if o.Limpiar {
		place = r.Host.SelectAll
	}
	if o.Limpiar || o.Fin {
		if err := place(ctx); err != nil {
			return err
		}
		time.Sleep(settle)
	}
	whole, err := r.Host.Type(ctx, o.S)
	f["bloque"] = whole
	return err
}
