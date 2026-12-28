// sayhop-hands moves the mouse and the keyboard on ONE window. It reads JSON orders from stdin and answers on stdout.
// It stops when the focus changes, when the person touches something or when it receives «parar».
package main

import (
	"flag"
	"os"
	"runtime"
	"strconv"
	"strings"

	"sayhop/hands/internal/action"
	"sayhop/hands/internal/host"
	"sayhop/hands/internal/person"
	"sayhop/hands/internal/protocol"
)

func init() { runtime.LockOSThread() } // macOS wants some calls on the first thread

func main() {
	talk := flag.String("hablar", "", "codes of the talk key, joined by «+»: holding it tells the agent, two short taps give permission; without it, one tap of the key Allow gives permission")
	blind := flag.Bool("ciego", false, "does not look at the keyboard or the mouse of the person: only for tests on another desktop")
	virtual := flag.Bool("prueba", false, "makes a virtual keyboard to give permission: only for tests")
	extra := host.Modes() // what only this system can do, such as recording the microphone on macOS
	flag.Parse()
	if extra() {
		return
	}
	if err := serve(chord(*talk), *blind, *virtual); err != nil {
		protocol.NewOut(os.Stdout).Send(protocol.Fields{"ok": false, "err": err.Error()})
		os.Exit(1)
	}
}

func chord(codes string) (c person.Chord) {
	for _, s := range strings.Split(codes, "+") {
		if n, err := strconv.Atoi(s); err == nil && n != 0 {
			c = append(c, n)
		}
	}
	return c
}

func serve(talk person.Chord, blind, virtual bool) error {
	out := protocol.NewOut(os.Stdout)
	info := host.About()
	who := person.New(person.Keys{Talk: talk, Allow: info.Allow, Stop: person.Chord{info.Esc}, Twins: info.Twins}, out.Send)
	simulate := func(code int, down bool) { who.Key(code, down) } // in here: a virtual keyboard would reach the real desktop
	if virtual {
		k, err := host.NewVirtualKey(info.Allow)
		if err != nil {
			return err
		}
		defer k.Close()
		simulate = func(_ int, down bool) { k.Press(down) }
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
			case o.Op == "atajos":
				who.Shortcuts(o.Hablar, o.Alto)
			case o.Op == "capturar":
				who.Catch(o.Si)
			case o.Op == "simular":
				if blind || virtual {
					codes := person.Chord(o.Codigos)
					if len(codes) == 0 {
						codes = who.TalkKeys()
					}
					simulateKeys(o.S, codes, simulate)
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

// simulateKeys presses («abajo»), lets go («arriba») or does both.
func simulateKeys(what string, codes person.Chord, press func(int, bool)) {
	if what != "arriba" {
		for _, c := range codes {
			press(c, true)
		}
	}
	if what != "abajo" {
		for i := len(codes) - 1; i >= 0; i-- {
			press(codes[i], false)
		}
	}
}
