// Package action carries out one order at a time, only on the window that the agent chose, and stops if the focus leaves it.
package action

import (
	"context"
	"errors"
	"fmt"
	"sync"
	"time"

	"sayhop/hands/internal/desktop"
	"sayhop/hands/internal/host"
	"sayhop/hands/internal/person"
	"sayhop/hands/internal/protocol"
)

// Text and keys reach a program by different ways: without a pause the text can arrive first.
const settle = 80 * time.Millisecond

var errWindow = errors.New("cambió la ventana activa")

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
		return fmt.Errorf("la ventana activa no es la permitida (%v)", err)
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
	switch o.Op {
	case "clic":
		return r.Host.Click(ctx, p, max(1, o.N))
	case "texto":
		return r.write(ctx, p, o, f)
	case "tecla":
		return r.Host.Keys(ctx, o.Teclas)
	case "mover":
		return r.Host.Move(ctx, p)
	case "scroll":
		return r.Host.Scroll(ctx, p, o.Dy)
	}
	return fmt.Errorf("orden desconocida %q", o.Op)
}

func (r *Runner) write(ctx context.Context, p desktop.Point, o protocol.Order, f protocol.Fields) error {
	if !o.Aqui {
		if err := r.Host.Click(ctx, p, 1); err != nil {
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
