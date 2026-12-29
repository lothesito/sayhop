package action

import (
	"context"
	"iter"
	"math"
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
	pointer *desktop.Point
	way     []desktop.Point
	onMove  func()
	dragged []desktop.Point // where the button went down, and all the way until it went up
	onDrag  func()
}

func (h *fake) note(s string) error   { h.did = append(h.did, s); return nil }
func (h *fake) Focused() (int, error) { return h.focus, nil }
func (h *fake) Click(ctx context.Context, _ desktop.Point, b desktop.Button, n int) error {
	h.clicked = true
	if h.onClick != nil {
		h.onClick(ctx)
	}
	return h.note([]string{"", "right "}[b] + []string{"", "click", "double click"}[n])
}
func (h *fake) Drag(_ context.Context, from desktop.Point, way iter.Seq[desktop.Point]) error {
	h.dragged = []desktop.Point{from}
	for p := range way {
		if h.dragged = append(h.dragged, p); h.onDrag != nil {
			h.onDrag()
		}
	}
	return h.note("drag")
}
func (h *fake) Clicked() bool                                  { return h.clicked }
func (h *fake) Keys(_ context.Context, k []string) error       { return h.note(k[0]) }
func (h *fake) SelectAll(context.Context) error                { return h.note("select all") }
func (h *fake) GoToEnd(context.Context) error                  { return h.note("end") }
func (h *fake) Type(_ context.Context, s string) (bool, error) { return true, h.note("«" + s + "»") }
func (h *fake) Pointer(context.Context) (desktop.Point, bool) {
	if h.pointer == nil {
		return desktop.Point{}, false
	}
	return *h.pointer, true
}
func (h *fake) Move(_ context.Context, way iter.Seq[desktop.Point]) error {
	for p := range way {
		if h.way = append(h.way, p); h.onMove != nil {
			h.onMove()
		}
	}
	return h.note("move")
}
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
		"click":          {protocol.Order{Op: "clic"}, []string{"move", "click"}},
		"right click":    {protocol.Order{Op: "clic", Boton: "derecho"}, []string{"move", "right click"}},
		"drag":           {protocol.Order{Op: "arrastrar", Hasta: []float64{90, 40}}, []string{"move", "drag"}},
		"drag nowhere":   {protocol.Order{Op: "arrastrar"}, []string{"release"}},
		"point":          {protocol.Order{Op: "mover"}, []string{"move"}},
		"double click":   {protocol.Order{Op: "clic", N: 2}, []string{"move", "double click"}},
		"replace text":   {protocol.Order{Op: "texto", S: "hola", Limpiar: true}, []string{"move", "click", "select all", "«hola»"}},
		"add at the end": {protocol.Order{Op: "texto", S: "hola", Fin: true}, []string{"move", "click", "end", "«hola»"}},
		"at the cursor":  {protocol.Order{Op: "texto", S: "hola", Aqui: true}, []string{"«hola»"}},
		"key":            {protocol.Order{Op: "tecla", Teclas: []string{"enter"}}, []string{"enter"}},
		"unknown order":  {protocol.Order{Op: "volar"}, []string{"release"}},
	} {
		t.Run(name, func(t *testing.T) {
			h := &fake{focus: 7}
			f := runner(h).Do(c.o)
			if !reflect.DeepEqual(h.did, c.want) || f["ok"] != (c.want[len(c.want)-1] != "release") {
				t.Fatal(h.did, f)
			}
		})
	}
}

func TestThePointerTravels(t *testing.T) {
	from := desktop.Point{X: 500, Y: 500}
	for name, c := range map[string]struct {
		o     protocol.Order
		first desktop.Point
		many  bool
	}{
		"from where it is":     {protocol.Order{Op: "clic", X: 100, Y: 100}, from, true},
		"straight there":       {protocol.Order{Op: "clic", X: 100, Y: 100, Salta: true}, desktop.Point{X: 100, Y: 100}, false},
		"only over its window": {protocol.Order{Op: "clic", X: 100, Y: 100, Ventana: []float64{0, 0, 300, 200}}, desktop.Point{X: 299, Y: 199}, true},
	} {
		t.Run(name, func(t *testing.T) {
			h := &fake{focus: 7, pointer: &from}
			runner(h).Do(c.o)
			if math.Hypot(h.way[0].X-c.first.X, h.way[0].Y-c.first.Y) > 1 || h.way[len(h.way)-1] != (desktop.Point{X: 100, Y: 100}) || len(h.way) > 10 != c.many {
				t.Fatal(len(h.way), h.way[0], h.way[len(h.way)-1])
			}
		})
	}
}

func TestADragHoldsTheButtonAllTheWay(t *testing.T) {
	h := &fake{focus: 7}
	runner(h).Do(protocol.Order{Op: "arrastrar", X: 100, Y: 100, Hasta: []float64{400, 300}})
	if first, last := h.dragged[0], h.dragged[len(h.dragged)-1]; first != (desktop.Point{X: 100, Y: 100}) || last != (desktop.Point{X: 400, Y: 300}) || len(h.dragged) < 20 {
		t.Fatal(len(h.dragged), first, last)
	}
}

func TestADragThatThePersonStopsIsLetGoWhereItBegan(t *testing.T) {
	h := &fake{focus: 7}
	r := runner(h)
	h.onDrag = func() {
		if len(h.dragged) == 10 {
			r.Person.Stop(person.ErrPerson)
		}
	}
	f := r.Do(protocol.Order{Op: "arrastrar", X: 100, Y: 100, Hasta: []float64{400, 300}})
	if last := h.dragged[len(h.dragged)-1]; f["ok"] != false || last != (desktop.Point{X: 100, Y: 100}) {
		t.Fatal(f, last)
	}
}

func TestNoClickWhenTheWindowChangesOnTheWay(t *testing.T) {
	h := &fake{focus: 7, pointer: &desktop.Point{X: 900}}
	h.onMove = func() { h.focus = 9 }
	if f := runner(h).Do(protocol.Order{Op: "clic"}); f["ok"] != false || h.clicked {
		t.Fatal(h.did, f)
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
