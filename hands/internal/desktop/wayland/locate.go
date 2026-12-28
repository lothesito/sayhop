//go:build linux

package wayland

import (
	"context"
	"os"
	"time"

	"golang.org/x/sys/unix"

	"sayhop/hands/internal/desktop"
	"sayhop/hands/internal/wl/wire"
)

// A compositor only tells where the pointer is to the program that is under it.
const locateLimit = 150 * time.Millisecond

type locator struct {
	c        *wire.Conn
	registry uint32
	globals  map[string][2]uint32 // interface → name, version
	screens  []*veil
	pointer  uint32
	at       desktop.Point
	found    bool
}

// veil is a transparent surface over a whole screen.
type veil struct {
	global, output, xdg, surface, layer, viewport uint32
	x, y                                          int32
}

// Locate covers each screen with a transparent surface for an instant, and the compositor says where the pointer came into it. Closing the
// connection takes the surfaces away.
func Locate(ctx context.Context) (desktop.Point, bool) {
	ctx, cancel := context.WithTimeout(ctx, locateLimit)
	defer cancel()
	c, err := wire.Dial(ctx)
	if err != nil {
		return desktop.Point{}, false
	}
	defer c.Close()
	defer context.AfterFunc(ctx, func() { _ = c.SetDeadline(time.Now()) })()
	l := &locator{c: c, globals: map[string][2]uint32{}}
	if l.ask() != nil {
		return desktop.Point{}, false
	}
	for !l.found {
		m, err := c.Read()
		if err != nil || l.handle(m) != nil {
			return desktop.Point{}, false
		}
	}
	return l.at, true
}

func (l *locator) send(obj uint32, op uint16, a *wire.Args) error { return l.c.Send(obj, op, a) }

func (l *locator) bind(iface string, name, version uint32) (uint32, error) {
	id := l.c.NewID()
	return id, l.send(l.registry, 0, (&wire.Args{}).U32(name).Str(iface).U32(version).U32(id))
}

func (l *locator) ask() error {
	l.registry = l.c.NewID()
	if err := l.send(wire.DisplayID, 1, (&wire.Args{}).U32(l.registry)); err != nil {
		return err
	}
	if err := l.c.Roundtrip(l.handle); err != nil {
		return err
	}
	id := map[string]uint32{}
	for _, iface := range []string{"wl_compositor", "wl_shm", "wl_seat", "zwlr_layer_shell_v1", "wp_viewporter", "zxdg_output_manager_v1"} {
		g, ok := l.globals[iface]
		if !ok {
			return ErrInputUnavailable
		}
		var err error
		if id[iface], err = l.bind(iface, g[0], 1); err != nil {
			return err
		}
	}
	buffer, err := l.onePixel(id["wl_shm"])
	if err != nil {
		return err
	}
	l.pointer = l.c.NewID()
	if err := l.send(id["wl_seat"], 0, (&wire.Args{}).U32(l.pointer)); err != nil { // get_pointer
		return err
	}
	for _, v := range l.screens {
		if v.output, err = l.bind("wl_output", v.global, 1); err != nil {
			return err
		}
		v.xdg, v.surface, v.layer, v.viewport = l.c.NewID(), l.c.NewID(), l.c.NewID(), l.c.NewID()
		for _, r := range []struct {
			obj uint32
			op  uint16
			a   *wire.Args
		}{
			{id["zxdg_output_manager_v1"], 1, (&wire.Args{}).U32(v.xdg).U32(v.output)},                                            // get_xdg_output
			{id["wl_compositor"], 0, (&wire.Args{}).U32(v.surface)},                                                               // create_surface
			{id["zwlr_layer_shell_v1"], 0, (&wire.Args{}).U32(v.layer).U32(v.surface).U32(v.output).U32(3).Str("sayhop-pointer")}, // get_layer_surface, over everything
			{id["wp_viewporter"], 1, (&wire.Args{}).U32(v.viewport).U32(v.surface)},                                               // get_viewport
			{v.layer, 1, (&wire.Args{}).U32(15)},                                                                                  // set_anchor: the four sides
			{v.layer, 2, (&wire.Args{}).I32(-1)},                                                                                  // set_exclusive_zone: also over the bars
			{v.surface, 6, nil},                                                                                                   // commit
		} {
			if err := l.send(r.obj, r.op, r.a); err != nil {
				return err
			}
		}
	}
	if err := l.c.Roundtrip(l.handle); err != nil {
		return err
	}
	for _, v := range l.screens {
		for _, r := range []struct {
			obj uint32
			op  uint16
			a   *wire.Args
		}{
			{v.surface, 1, (&wire.Args{}).U32(buffer).I32(0).I32(0)},               // attach
			{v.surface, 2, (&wire.Args{}).I32(0).I32(0).I32(1 << 20).I32(1 << 20)}, // damage
			{v.surface, 6, nil}, // commit
		} {
			if err := l.send(r.obj, r.op, r.a); err != nil {
				return err
			}
		}
	}
	return nil
}

// onePixel is a transparent picture that each surface stretches to its size.
func (l *locator) onePixel(shm uint32) (uint32, error) {
	fd, err := unix.MemfdCreate("sayhop", unix.MFD_CLOEXEC)
	if err != nil {
		return 0, err
	}
	f := os.NewFile(uintptr(fd), "sayhop")
	defer f.Close()
	if err := f.Truncate(4); err != nil {
		return 0, err
	}
	pool, buffer := l.c.NewID(), l.c.NewID()
	if err := l.c.SendWithFD(shm, 0, (&wire.Args{}).U32(pool).I32(4), fd); err != nil {
		return 0, err
	}
	return buffer, l.send(pool, 0, (&wire.Args{}).U32(buffer).I32(0).I32(1).I32(1).I32(4).U32(0)) // ARGB
}

func (l *locator) handle(m wire.Message) error {
	r := wire.NewReader(m.Args)
	switch {
	case m.Obj == wire.DisplayID:
		return l.c.DispatchCommon(m)
	case m.Obj == l.registry && m.Opcode == 0:
		name, iface, version := r.U32(), r.Str(), r.U32()
		if l.globals[iface] = [2]uint32{name, version}; iface == "wl_output" {
			l.screens = append(l.screens, &veil{global: name})
		}
	case m.Obj == l.pointer && m.Opcode == 0: // enter
		_, surface, x, y := r.U32(), r.U32(), float64(r.I32())/256, float64(r.I32())/256
		for _, v := range l.screens {
			if v.surface == surface {
				l.at, l.found = desktop.Point{X: float64(v.x) + x, Y: float64(v.y) + y}, true
			}
		}
	}
	for _, v := range l.screens {
		switch {
		case m.Obj == v.xdg && m.Opcode == 0:
			v.x, v.y = r.I32(), r.I32()
		case m.Obj == v.layer && m.Opcode == 0: // configure
			serial, w, h := r.U32(), r.U32(), r.U32()
			if err := l.send(v.layer, 6, (&wire.Args{}).U32(serial)); err != nil { // ack_configure
				return err
			}
			return l.send(v.viewport, 2, (&wire.Args{}).I32(int32(w)).I32(int32(h))) // set_destination
		}
	}
	return r.Err()
}
