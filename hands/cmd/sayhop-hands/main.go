// sayhop-hands moves the mouse and the keyboard on ONE window. It reads JSON orders from stdin and answers on stdout.
// It stops when the focus changes, when the person touches something or when it receives «parar».
package main

import (
	"flag"
	"os"
	"runtime"

	"sayhop/hands/internal/action"
	"sayhop/hands/internal/host"
	"sayhop/hands/internal/person"
	"sayhop/hands/internal/protocol"
)

func init() { runtime.LockOSThread() } // macOS wants some calls on the first thread

func main() {
	talk := flag.Int("hablar", 0, "code of the talk key: holding it tells the agent, two short taps give permission; 0 = one tap of the key Allow gives permission")
	blind := flag.Bool("ciego", false, "does not look at the keyboard or the mouse of the person: only for tests on another desktop")
	virtual := flag.Bool("prueba", false, "makes a virtual keyboard to give permission: only for tests")
	extra := host.Modes() // what only this system can do, such as recording the microphone on macOS
	flag.Parse()
	if extra() {
		return
	}
	if err := serve(*talk, *blind, *virtual); err != nil {
		protocol.NewOut(os.Stdout).Send(protocol.Fields{"ok": false, "err": err.Error()})
		os.Exit(1)
	}
}

func serve(talk int, blind, virtual bool) error {
	out := protocol.NewOut(os.Stdout)
	info := host.About()
	who := person.New(person.Keys{Talk: talk, Allow: info.Allow, Esc: info.Esc}, out.Send)
	simulate := func(down bool) { who.Talk(down) } // in here: a virtual keyboard would reach the real desktop
	if virtual {
		k, err := host.NewVirtualKey(info.Allow)
		if err != nil {
			return err
		}
		defer k.Close()
		simulate = k.Press
	}
	if !blind {
		if err := host.Watch(who.Key); err != nil {
			return err
		}
	}
	h, err := host.New()
	if err != nil {
		return err
	}
	defer h.Close()
	defer h.ReleaseAll()
	run := action.Runner{Host: h, Person: who, Every: info.FocusEvery}
	orders := make(chan protocol.Order, 8)
	go func() {
		defer close(orders)
		protocol.Read(os.Stdin, func(o protocol.Order) {
			switch {
			case o.Op == "parar": // it does not wait in the queue
				who.Stop(person.ErrStop)
			case o.Op == "simular":
				if blind || virtual {
					simulateKey(o.S, simulate)
				}
			default:
				orders <- o
			}
		})
		who.Stop(person.ErrEnd)
	}()
	out.Send(protocol.Fields{"ok": true, "ev": "listo"})
	for o := range orders {
		out.Send(run.Do(o))
	}
	return nil
}

// simulateKey presses («abajo»), lets go («arriba») or does both.
func simulateKey(what string, press func(bool)) {
	if what != "arriba" {
		press(true)
	}
	if what != "abajo" {
		press(false)
	}
}
