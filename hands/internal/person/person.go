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
)

var (
	ErrPerson = errors.New("persona") // they touched something
	ErrStop   = errors.New("parar")   // the agent asked to stop
	ErrEnd    = errors.New("fin")     // the agent is gone
)

// Keys are the codes that mean something. The rest are never looked at nor kept.
type Keys struct {
	Talk  int // held to talk; 0 = there is none, and one tap of Allow gives permission
	Allow int
	Stop  int // twice in a row stops everything
}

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

	catching bool // the next key is a new shortcut, not an order
	skip     int  // the key that was caught: letting go of it means nothing
}

func New(k Keys, tell func(protocol.Fields)) *Person {
	return &Person{Keys: k, Tell: tell, Now: time.Now}
}

// Key is called for every key or mouse button that goes down or up.
func (p *Person) Key(code int, down bool) {
	if p.caught(code, down) {
		return
	}
	p.mu.Lock()
	keys := p.Keys
	p.mu.Unlock()
	if keys.Talk != 0 && code == keys.Talk {
		p.Talk(down)
		return
	}
	if !down {
		return
	}
	allows := keys.Talk == 0 && code == keys.Allow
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
func (p *Person) Shortcuts(talk, stop int) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.Keys.Talk, p.Keys.Stop = talk, stop
	p.stopAt = time.Time{}
}

// TalkKey is the code of the talk key now.
func (p *Person) TalkKey() int {
	p.mu.Lock()
	defer p.mu.Unlock()
	return p.Keys.Talk
}

// Catch makes the next key a new shortcut: its code goes to the agent and it does nothing else.
func (p *Person) Catch(on bool) {
	p.mu.Lock()
	defer p.mu.Unlock()
	p.catching = on
}

func (p *Person) caught(code int, down bool) bool {
	p.mu.Lock()
	catches := down && p.catching
	if catches {
		p.catching, p.skip = false, code
	}
	released := !down && p.skip != 0 && code == p.skip
	if released {
		p.skip = 0
	}
	p.mu.Unlock()
	if catches {
		p.Tell(protocol.Fields{"ev": "captura", "codigo": code})
	}
	return catches || released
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
	if code != p.Keys.Stop {
		p.stopAt = time.Time{}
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
