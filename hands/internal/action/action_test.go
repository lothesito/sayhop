package action

import (
	"context"
	"reflect"
	"testing"
	"time"

	"sayhop/hands/internal/desktop"
	"sayhop/hands/internal/person"
	"sayhop/hands/internal/protocol"
)

// fake is a computer that writes down what is done to it.
type fake struct {
	did     []string
	focus   int
	clicked bool
	onClick func(ctx context.Context)
}

func (h *fake) note(s string) error   { h.did = append(h.did, s); return nil }
func (h *fake) Focused() (int, error) { return h.focus, nil }
func (h *fake) Click(ctx context.Context, _ desktop.Point, n int) error {
	h.clicked = true
	if h.onClick != nil {
		h.onClick(ctx)
	}
	return h.note([]string{"", "click", "double click"}[n])
}
func (h *fake) Clicked() bool                                    { return h.clicked }
func (h *fake) Keys(_ context.Context, k []string) error         { return h.note(k[0]) }
func (h *fake) SelectAll(context.Context) error                  { return h.note("select all") }
func (h *fake) GoToEnd(context.Context) error                    { return h.note("end") }
func (h *fake) Type(_ context.Context, s string) (bool, error)   { return true, h.note("«" + s + "»") }
func (h *fake) Move(context.Context, desktop.Point) error        { return h.note("move") }
func (h *fake) Scroll(context.Context, desktop.Point, int) error { return h.note("scroll") }
func (h *fake) ReleaseAll() error                                { return h.note("release") }
func (h *fake) Close()                                           {}

func runner(h *fake) *Runner {
	r := &Runner{Host: h, Person: person.New(person.Keys{}, func(protocol.Fields) {}), Every: time.Millisecond}
	r.Do(protocol.Order{Op: "ventana", ID: 7})
	return r
}

func TestOrders(t *testing.T) {
	for name, c := range map[string]struct {
		o    protocol.Order
		want []string
	}{
		"click":          {protocol.Order{Op: "clic"}, []string{"click"}},
		"point":          {protocol.Order{Op: "mover"}, []string{"move"}},
		"double click":   {protocol.Order{Op: "clic", N: 2}, []string{"double click"}},
		"replace text":   {protocol.Order{Op: "texto", S: "hola", Limpiar: true}, []string{"click", "select all", "«hola»"}},
		"add at the end": {protocol.Order{Op: "texto", S: "hola", Fin: true}, []string{"click", "end", "«hola»"}},
		"at the cursor":  {protocol.Order{Op: "texto", S: "hola", Aqui: true}, []string{"«hola»"}},
		"key":            {protocol.Order{Op: "tecla", Teclas: []string{"enter"}}, []string{"enter"}},
		"unknown order":  {protocol.Order{Op: "volar"}, []string{"release"}},
	} {
		t.Run(name, func(t *testing.T) {
			h := &fake{focus: 7}
			f := runner(h).Do(c.o)
			if !reflect.DeepEqual(h.did, c.want) || f["ok"] != (c.o.Op != "volar") {
				t.Fatal(h.did, f)
			}
		})
	}
}

func TestNothingIsDoneOnAnotherWindow(t *testing.T) {
	h := &fake{focus: 8}
	if f := runner(h).Do(protocol.Order{Op: "clic"}); f["ok"] != false || h.clicked {
		t.Fatal(h.did, f)
	}
}

func TestAClickThatOpensAWindowIsFine(t *testing.T) {
	h := &fake{focus: 7}
	h.onClick = func(ctx context.Context) { h.focus = 9; <-ctx.Done() }
	if f := runner(h).Do(protocol.Order{Op: "clic"}); f["ok"] != true {
		t.Fatal(f)
	}
}

func TestTextStopsWhenTheWindowChanges(t *testing.T) {
	h := &fake{focus: 7}
	h.onClick = func(ctx context.Context) { h.focus = 9; <-ctx.Done() }
	if f := runner(h).Do(protocol.Order{Op: "texto", S: "secreto"}); f["ok"] != false {
		t.Fatal(f)
	}
}
