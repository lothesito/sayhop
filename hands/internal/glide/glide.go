// Package glide is how the pointer travels: a line that a hand could draw, fast at the start and slow at the end. It is the same on every system.
package glide

import (
	"context"
	"iter"
	"math"
	"time"

	"sayhop/hands/internal/desktop"
)

const (
	every = 4 * time.Millisecond // smooth on a screen of 240 Hz
	inset = 3                    // how far inside the menu the pointer goes in
)

// Path is a line from where the pointer is to where it goes.
type Path struct {
	points []desktop.Point
	length float64
	bow    float64 // how much it bends to one side, as nobody moves in a perfectly straight line
}

// To is the path between two points. columns are the left and right sides of the menu that the target is in: the pointer goes into it by the
// nearest side and then moves inside, because crossing the entry next to it would open another menu. nil = no menu is open.
func To(from, to desktop.Point, columns []float64) Path {
	p := Path{points: []desktop.Point{from}}
	if len(columns) == 2 && columns[1]-columns[0] > 2*inset {
		x := min(max(from.X, columns[0]+inset), columns[1]-inset)
		p.points = append(p.points, desktop.Point{X: x, Y: from.Y}, desktop.Point{X: x, Y: to.Y})
	}
	p.points = append(p.points, to)
	for i, b := range p.points[1:] {
		p.length += distance(p.points[i], b)
	}
	if len(p.points) == 2 {
		p.bow = min(p.length*.05, 30)
	}
	return p
}

// Time grows with the distance, but little: a hand also goes faster when it goes far.
func (p Path) Time() time.Duration {
	if p.length < 2 {
		return 0
	}
	return time.Duration((60 + 95*math.Log1p(p.length/60)) * float64(time.Millisecond))
}

// At is where the pointer is after a part of the time, from 0 to 1.
func (p Path) At(part float64) desktop.Point {
	last := p.points[len(p.points)-1]
	if part >= 1 || p.length == 0 {
		return last
	}
	t := math.Pow(max(part, 0), .8)       // a hand is fastest before the middle
	done := t * t * t * (10 + t*(6*t-15)) // and starts and stops without a jerk
	left, side := done*p.length, p.bow*math.Sin(math.Pi*done)
	for i, b := range p.points[1:] {
		a := p.points[i]
		d := distance(a, b)
		if left > d || d == 0 {
			left -= d
			continue
		}
		ux, uy := (b.X-a.X)/d, (b.Y-a.Y)/d
		if ux < 0 {
			side = -side // it always bends upwards
		}
		return desktop.Point{X: a.X + ux*left + uy*side, Y: a.Y + uy*left - ux*side}
	}
	return last
}

// Steps gives each point at its moment. It ends at the target, or before if ctx ends.
func (p Path) Steps(ctx context.Context) iter.Seq[desktop.Point] {
	return func(yield func(desktop.Point) bool) {
		start, total := time.Now(), p.Time()
		tick := time.NewTicker(every)
		defer tick.Stop()
		for {
			gone := time.Since(start)
			if gone >= total {
				yield(p.At(1))
				return
			}
			if !yield(p.At(float64(gone) / float64(total))) {
				return
			}
			select {
			case <-ctx.Done():
				return
			case <-tick.C:
			}
		}
	}
}

func distance(a, b desktop.Point) float64 { return math.Hypot(b.X-a.X, b.Y-a.Y) }
