// Package person keeps track of what the person does with the keyboard and the mouse while the agent works:
// anything they press stops the action, two short taps of the talk key give permission, and Esc twice stops everything.
package person

import (
	"context"
	"errors"
	"sync"
	"time"

	"sayhop/hands/internal/protocol"
)

const (
	tap       = 300 * time.Millisecond // a shorter press of the talk key is a tap
	doubleTap = 700 * time.Millisecond // between the two taps that give permission
	doubleEsc = time.Second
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
	Esc   int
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
	escAt  time.Time
}

func New(k Keys, tell func(protocol.Fields)) *Person {
	return &Person{Keys: k, Tell: tell, Now: time.Now}
}

// Key is called for every key or mouse button that goes down or up.
func (p *Person) Key(code int, down bool) {
	if p.Keys.Talk != 0 && code == p.Keys.Talk {
		p.Talk(down)
		return
	}
	if !down {
		return
	}
	allows := p.Keys.Talk == 0 && code == p.Keys.Allow
	p.mu.Lock()
	stopAll := p.esc(code)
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

func (p *Person) esc(code int) bool {
	if code != p.Keys.Esc {
		p.escAt = time.Time{}
		return false
	}
	now := p.Now()
	if now.Sub(p.escAt) < doubleEsc {
		p.escAt = time.Time{}
		return true
	}
	p.escAt = now
	return false
}
