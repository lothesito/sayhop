package glide

import (
	"context"
	"math"
	"testing"
	"time"

	"sayhop/hands/internal/desktop"
)

func walk(p Path) (points []desktop.Point) {
	for i := 0; i <= 200; i++ {
		points = append(points, p.At(float64(i)/200))
	}
	return points
}

func TestFromOnePointToTheOther(t *testing.T) {
	from, to := desktop.Point{X: 900, Y: 100}, desktop.Point{X: 100, Y: 700}
	w := walk(To(from, to, nil))
	if w[0] != from || w[200] != to {
		t.Fatal(w[0], w[200])
	}
	biggest, where := 0., 0
	for i, p := range w[1:] {
		if d := distance(w[i], p); d > biggest {
			biggest, where = d, i
		}
		if distance(p, to) > distance(w[i], to)+.5 {
			t.Fatal("it goes back at", i, w[i], p)
		}
	}
	if where < 50 || where > 100 || biggest > 25 {
		t.Fatal("fastest at", where, "with", biggest)
	}
}

func TestItBendsUpwards(t *testing.T) {
	for _, x := range []float64{0, 1000} {
		if m := To(desktop.Point{X: x, Y: 500}, desktop.Point{X: 1000 - x, Y: 500}, nil).At(.45); m.Y > 480 || m.Y < 460 {
			t.Fatal(x, m)
		}
	}
}

// The bar of menus is 24 high and its entries are 60 wide: Edit is from 60 to 120, and its list from 60 to 260.
func TestAMenuNextToItIsNeverCrossed(t *testing.T) {
	button, entry := desktop.Point{X: 90, Y: 12}, desktop.Point{X: 160, Y: 200}
	for _, p := range walk(To(button, entry, []float64{60, 260})) {
		if p.Y < 24 && p.X > 120 {
			t.Fatal("over the next menu", p)
		}
	}
	crossed := false
	for _, p := range walk(To(button, desktop.Point{X: 200, Y: 40}, nil)) {
		crossed = crossed || p.Y < 24 && p.X > 120
	}
	if !crossed {
		t.Fatal("without the menu the path should cross: this test would prove nothing")
	}
}

func TestIntoAListOfTheSide(t *testing.T) { // from an entry at the height 100, 20 high, to a list that opens from 260 on
	for _, p := range walk(To(desktop.Point{X: 160, Y: 100}, desktop.Point{X: 340, Y: 180}, []float64{260, 420})) {
		if p.X < 260 && math.Abs(p.Y-100) > 10 {
			t.Fatal("over another entry", p)
		}
	}
}

func TestTime(t *testing.T) {
	last := time.Duration(0)
	for _, d := range []float64{0, 1, 60, 300, 1000, 2500} {
		now := To(desktop.Point{}, desktop.Point{X: d}, nil).Time()
		if now < last || now > 450*time.Millisecond || d < 2 && now != 0 {
			t.Fatal(d, now)
		}
		last = now
	}
}

func TestStepsTakeTheirTimeAndCanStop(t *testing.T) {
	p, start, n := To(desktop.Point{}, desktop.Point{X: 300}, nil), time.Now(), 0
	var at desktop.Point
	for at = range p.Steps(context.Background()) {
		n++
	}
	if took := time.Since(start); at.X != 300 || n < 20 || took < p.Time() || took > p.Time()+80*time.Millisecond {
		t.Fatal(at, n, took, p.Time())
	}
	ctx, cancel := context.WithCancel(context.Background())
	defer cancel()
	for at = range p.Steps(ctx) {
		cancel()
	}
	if at.X == 300 {
		t.Fatal("it did not stop")
	}
}
