package person

import (
	"context"
	"slices"
	"testing"
	"time"

	"sayhop/hands/internal/protocol"
)

const talk, esc, other = 97, 1, 30

type world struct {
	*Person
	at    time.Time
	lines []protocol.Fields
}

func newWorld() *world {
	w := &world{at: time.Unix(1000, 0)}
	w.Person = New(Keys{Talk: Chord{talk}, Stop: Chord{esc}, Twins: map[int]int{97: 29}}, func(f protocol.Fields) { w.lines = append(w.lines, f) })
	w.Now = func() time.Time { return w.at }
	return w
}
func (w *world) wait(ms int) { w.at = w.at.Add(time.Duration(ms) * time.Millisecond) }
func (w *world) press(code, ms int) {
	w.Key(code, true)
	w.wait(ms)
	w.Key(code, false)
}

// ask starts a question, does something, and returns the answer.
func (w *world) ask(do func()) bool {
	got := make(chan bool)
	go func() { got <- w.Ask(300 * time.Millisecond) }()
	for {
		w.mu.Lock()
		waiting := w.answer != nil
		w.mu.Unlock()
		if waiting {
			break
		}
		time.Sleep(time.Millisecond)
	}
	do()
	return <-got
}

func TestAnyKeyStopsTheAction(t *testing.T) {
	w := newWorld()
	ctx, _, end := w.Begin()
	defer end()
	w.Key(other, true)
	if context.Cause(ctx) != ErrPerson {
		t.Fatal("the action goes on")
	}
}

func TestAnActionThatEndedIsNotStopped(t *testing.T) {
	w := newWorld()
	_, _, end := w.Begin()
	end()
	w.Key(other, true)
	if w.lines[0]["permiso"] != false {
		t.Fatal(w.lines)
	}
}

func TestPermission(t *testing.T) {
	for name, c := range map[string]struct {
		do   func(*world)
		want bool
	}{
		"two taps":            {func(w *world) { w.press(talk, 80); w.wait(200); w.press(talk, 80) }, true},
		"one tap":             {func(w *world) { w.press(talk, 80) }, false},
		"two slow taps":       {func(w *world) { w.press(talk, 80); w.wait(900); w.press(talk, 80) }, false},
		"holding":             {func(w *world) { w.press(talk, 900) }, false},
		"holding after a tap": {func(w *world) { w.press(talk, 80); w.wait(100); w.press(talk, 900) }, false},
		"another key":         {func(w *world) { w.press(other, 80) }, false},
		"the agent stops":     {func(w *world) { w.Stop(ErrStop) }, false},
		"nobody answers":      {func(w *world) {}, false},
	} {
		t.Run(name, func(t *testing.T) {
			w := newWorld()
			if got := w.ask(func() { c.do(w) }); got != c.want {
				t.Fatalf("got %v", got)
			}
		})
	}
}

func TestATapFromBeforeTheQuestionDoesNotCount(t *testing.T) {
	w := newWorld()
	w.press(talk, 80)
	w.wait(100)
	if w.ask(func() { w.press(talk, 80) }) {
		t.Fatal("one tap gave permission")
	}
}

func TestEscTwiceStopsEverything(t *testing.T) {
	w := newWorld()
	w.press(esc, 50)
	w.wait(300)
	w.press(esc, 50)
	if w.lines[0]["alto"] != false || w.lines[1]["alto"] != true {
		t.Fatal(w.lines)
	}
}

func TestAKeyBetweenTheTwoEscDoesNotCount(t *testing.T) {
	w := newWorld()
	w.press(esc, 50)
	w.press(other, 50)
	w.press(esc, 50)
	if w.lines[2]["alto"] != false {
		t.Fatal(w.lines)
	}
}

func (w *world) told(ev string) []protocol.Fields {
	var found []protocol.Fields
	for _, f := range w.lines {
		if f["ev"] == ev {
			found = append(found, f)
		}
	}
	return found
}

func TestACaughtKeyIsNotAnOrder(t *testing.T) {
	w := newWorld()
	w.Catch(true)
	w.press(talk, 100)
	if c := w.told("captura"); len(c) != 1 || !slices.Equal(c[0]["codigos"].(Chord), Chord{talk}) {
		t.Fatal("the key was not caught", w.lines)
	}
	if len(w.told("hablar")) != 0 {
		t.Fatal("choosing the talk key opened the microphone")
	}
	w.press(talk, 100)
	if len(w.told("hablar")) != 2 {
		t.Fatal("only one key is caught")
	}
}

func TestShortcutsChangeWhileItRuns(t *testing.T) {
	w := newWorld()
	w.Shortcuts(Chord{other}, Chord{talk})
	w.press(other, 100)
	if len(w.told("hablar")) != 2 {
		t.Fatal("the new talk key does nothing")
	}
	w.press(talk, 50)
	w.press(talk, 50)
	if p := w.told("persona"); len(p) != 2 || p[1]["alto"] != true {
		t.Fatal("the new stop key does not stop", p)
	}
}

const ctrl, rightCtrl, super, space = 29, 97, 125, 57

func (w *world) chord(ms int, codes ...int) {
	for _, c := range codes {
		w.Key(c, true)
	}
	w.wait(ms)
	for _, c := range slices.Backward(codes) {
		w.Key(c, false)
	}
}

func chordWorld() *world {
	w := newWorld()
	w.Shortcuts(Chord{ctrl, space}, Chord{esc})
	return w
}

func TestAChordTalksOnlyWithAllItsKeysAndNoMore(t *testing.T) {
	for name, c := range map[string]struct {
		codes []int
		want  int
	}{
		"the chord":          {[]int{ctrl, space}, 2},
		"with the other one": {[]int{rightCtrl, space}, 2},
		"half":               {[]int{ctrl}, 0},
		"the other half":     {[]int{space}, 0},
		"with one more":      {[]int{ctrl, super, space}, 0},
	} {
		t.Run(name, func(t *testing.T) {
			w := chordWorld()
			w.chord(100, c.codes...)
			if got := len(w.told("hablar")); got != c.want {
				t.Fatalf("got %d, %v", got, w.lines)
			}
		})
	}
}

func TestAChordTwiceGivesPermission(t *testing.T) {
	w := chordWorld()
	if !w.ask(func() { w.chord(80, ctrl, space); w.wait(200); w.chord(80, ctrl, space) }) {
		t.Fatal("its first key counted as another key")
	}
}

func TestAChordIsCaughtWhole(t *testing.T) {
	w := newWorld()
	w.Catch(true)
	w.chord(80, rightCtrl, space)
	if c := w.told("captura"); len(c) != 1 || !slices.Equal(c[0]["codigos"].(Chord), Chord{ctrl, space}) {
		t.Fatal(w.lines)
	}
	if len(w.lines) != 1 {
		t.Fatal("letting go of the keys did something", w.lines)
	}
}
