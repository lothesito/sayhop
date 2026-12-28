// Package person keeps track of what the person does with the keyboard and the mouse while the agent works:
// anything they press stops the action, two short taps of the talk key give permission, and the stop key twice stops everything.
package person

import (
	"context"
	"errors"
	"sync"
	"time"

	"sayhop/hands/internal/protocol"
)

const (
	tap        = 300 * time.Millisecond // a shorter press of the talk key is a tap
	doubleTap  = 700 * time.Millisecond // between the two taps that give permission
	doubleStop = time.Second
	forgotten  = 30 * time.Second
)

var (
	ErrPerson = errors.New("persona") // they touched something
	ErrStop   = errors.New("parar")   // the agent asked to stop
	ErrEnd    = errors.New("fin")     // the agent is gone
)

// Chord is a shortcut: one key, or several held together.
type Chord []int

// Keys are the codes that mean something. The rest are never kept.
type Keys struct {
	Talk  Chord // held to talk; empty = there is none, and one tap of Allow gives permission
	Allow int
	Stop  Chord // twice in a row stops everything
	// Twins says which key of the left side does the same as one of the right. In a chord either one will do.
	Twins map[int]int
}

const firstButton = 256 // codes from here on, and the negative ones, are mouse buttons: nobody holds them to make a chord

type Person struct {
	Keys Keys
	Tell func(protocol.Fields)
	Now  func() time.Time

	mu     sync.Mutex
	cancel context.CancelCauseFunc // action in progress
	answer chan bool               // question in progress
	talkAt time.Time
	tapAt  time.Time // end of the last short tap
	stopAt time.Time

	held    map[int]time.Time // the keys that are down now, and since when
	talking bool              // the talk chord is down

	catching bool         // the next keys are a new shortcut, not an order
	chosen   Chord        // the ones pressed so far, in order
	skip     map[int]bool // the keys that were caught: letting go of them means nothing
}

func New(k Keys, tell func(protocol.Fields)) *Person {
	return &Person{Keys: k, Tell: tell, Now: time.Now, held: map[int]time.Time{}, skip: map[int]bool{}}
}

// Key is called for every key or mouse button that goes down or up.
func (p *Person) Key(code int, down bool) {
	if p.caught(code, down) {
		return
	}
	p.mu.Lock()
	if down {
		p.held[code] = p.Now()
	} else {
		delete(p.held, code)
	}
	keys, was := p.Keys, p.talking
	p.talking = p.isDown(keys.Talk) && (was || p.alone(keys.Talk))
	is := p.talking
	waits := down && !is && len(keys.Talk) > 1 && p.isPart(code, keys.Talk) && code != keys.Talk[len(keys.Talk)-1] // half of the talk chord is not an answer nor a stop
	p.mu.Unlock()
	if is != was {
		p.Talk(is)
		return
	}
	if !down || waits {
		return
	}
	allows := len(keys.Talk) == 0 && code == keys.Allow
	p.mu.Lock()
	stopAll := p.twice(code)
	asked := p.reply(allows)
	if !asked {
		p.interrupt(ErrPerson)
	}
	p.mu.Unlock()
	p.Tell(protocol.Fields{"ev": "persona", "permiso": asked && allows, "alto": stopAll})
}

// Talk is the talk key: holding it means «I am talking» and stops what is going on; two short taps in a row give permission. Holding never does.
func (p *Person) Talk(down bool) {
	p.mu.Lock()
	now := p.Now()
	f := protocol.Fields{"ev": "hablar", "si": down}
	if down {
		p.talkAt = now
		p.interrupt(ErrPerson)
	} else {
		held := now.Sub(p.talkAt)
		f["ms"] = held.Milliseconds()
		switch {
		case held >= tap:
			p.tapAt = time.Time{}
			p.reply(false)
		case now.Sub(p.tapAt) < doubleTap:
			p.tapAt = time.Time{}
			p.reply(true)
		default:
			p.tapAt = now
		}
	}
	p.mu.Unlock()
	p.Tell(f)
}

// Shortcuts changes the keys while it runs.
func (p *Person) Shortcuts(talk, stop Chord) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.Keys.Talk, p.Keys.Stop = talk, stop
	p.stopAt = time.Time{}
}

// TalkKeys are the codes of the talk key now.
func (p *Person) TalkKeys() Chord {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.Keys.Talk
}

// Catch makes the next keys a new shortcut: when the first one is let go, the codes go to the agent. They do nothing else.
func (p *Person) Catch(on bool) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.catching, p.chosen = on, nil
}

func (p *Person) caught(code int, down bool) bool {
	p.mu.Lock()
	if !down && p.skip[code] { // it was pressed to choose
		delete(p.skip, code)
		if !p.catching || len(p.chosen) == 0 {
			p.mu.Unlock()
			return true
		}
	} else if !p.catching || !down {
		p.mu.Unlock()
		return false
	}
	button := code < 0 || code >= firstButton
	if down {
		p.chosen = append(p.chosen, code)
		p.skip[code] = !button || code > 0
	}
	var ready Chord
	if !down || button {
		ready, p.catching, p.chosen = p.chosen, false, nil
	}
	p.mu.Unlock()
	if len(ready) > 1 {
		for i, c := range ready {
			if left, ok := p.Keys.Twins[c]; ok {
				ready[i] = left
			}
		}
	}
	if ready != nil {
		p.Tell(protocol.Fields{"ev": "captura", "codigos": ready})
	}
	return true
}

// Stop cuts the action and answers «no» to a pending question.
func (p *Person) Stop(why error) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.interrupt(why)
	p.reply(false)
}

// Ask waits for permission. No answer is a no.
func (p *Person) Ask(wait time.Duration) bool {
	c := make(chan bool, 1)
	p.mu.Lock()
	p.answer, p.tapAt = c, time.Time{} // a tap from before does not count
	p.mu.Unlock()
	defer func() {
		p.mu.Lock()
		p.answer = nil
		p.mu.Unlock()
	}()
	select {
	case yes := <-c:
		return yes
	case <-time.After(wait):
		return false
	}
}

// Begin returns the context of an action that the person can stop. Call the second value when it ends.
func (p *Person) Begin() (context.Context, context.CancelCauseFunc, func()) {
	ctx, cancel := context.WithCancelCause(context.Background())
	p.mu.Lock()
	p.cancel = cancel
	p.mu.Unlock()
	return ctx, cancel, func() {
		p.mu.Lock()
		p.cancel = nil
		p.mu.Unlock()
		cancel(nil)
	}
}

// The ones below need the lock.

func (p *Person) interrupt(why error) {
	if p.cancel != nil {
		p.cancel(why)
	}
}

func (p *Person) reply(yes bool) bool {
	if p.answer == nil {
		return false
	}
	select {
	case p.answer <- yes:
	default:
	}
	return true
}

func (p *Person) twice(code int) bool {
	if !p.isPart(code, p.Keys.Stop) {
		p.stopAt = time.Time{}
		return false
	}
	if !p.isDown(p.Keys.Stop) {
		return false
	}
	now := p.Now()
	if now.Sub(p.stopAt) < doubleStop {
		p.stopAt = time.Time{}
		return true
	}
	p.stopAt = now
	return false
}

// same says if a key that is down does for one of a chord. Alone, the right key is not the left one.
func (p *Person) same(key, wanted int, c Chord) bool {
	return key == wanted || len(c) > 1 && (p.Keys.Twins[key] == wanted || p.Keys.Twins[wanted] == key) && key != 0
}

// alone says if nothing else is down: Ctrl+Super+Space is not Ctrl+Space. A key that seems down for very long is one whose release was missed.
func (p *Person) alone(c Chord) bool {
	for key, since := range p.held {
		if len(c) > 1 && !p.isPart(key, c) && p.Now().Sub(since) < forgotten {
			return false
		}
	}
	return true
}

func (p *Person) isPart(key int, c Chord) bool {
	for _, wanted := range c {
		if p.same(key, wanted, c) {
			return true
		}
	}
	return false
}

func (p *Person) isDown(c Chord) bool {
	for _, wanted := range c {
		found := false
		for key := range p.held {
			found = found || p.same(key, wanted, c)
		}
		if !found {
			return false
		}
	}
	return len(c) > 0
}
