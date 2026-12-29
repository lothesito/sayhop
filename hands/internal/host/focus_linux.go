package host

import (
	"bufio"
	"encoding/binary"
	"encoding/json"
	"errors"
	"io"
	"net"
	"os"
	"path/filepath"
	"strconv"
	"strings"
	"time"
)

// focusSource asks the compositor which window has the focus.
type focusSource interface {
	focused() (int, error)
	close()
}

func newFocus() (focusSource, error) {
	if s := os.Getenv("NIRI_SOCKET"); s != "" {
		c, err := net.Dial("unix", s)
		return &niri{c, bufio.NewReader(c)}, err
	}
	if s := os.Getenv("HYPRLAND_INSTANCE_SIGNATURE"); s != "" {
		return hyprland(filepath.Join(os.Getenv("XDG_RUNTIME_DIR"), "hypr", s, ".socket.sock")), nil
	}
	if s := os.Getenv("SWAYSOCK"); s != "" {
		c, err := net.Dial("unix", s)
		return &sway{c}, err
	}
	return nil, errors.New("there is no session of niri, sway or Hyprland")
}

func soon() time.Time { return time.Now().Add(time.Second) }

type niri struct {
	c net.Conn
	r *bufio.Reader
}

func (n *niri) close() { n.c.Close() }
func (n *niri) focused() (int, error) {
	_ = n.c.SetDeadline(soon())
	if _, err := n.c.Write([]byte("\"FocusedWindow\"\n")); err != nil {
		return 0, err
	}
	line, err := n.r.ReadBytes('\n')
	if err != nil {
		return 0, err
	}
	var v struct {
		Ok struct {
			FocusedWindow *struct {
				ID int `json:"id"`
			}
		}
	}
	if err := json.Unmarshal(line, &v); err != nil {
		return 0, err
	}
	if v.Ok.FocusedWindow == nil {
		return NoWindow, nil
	}
	return v.Ok.FocusedWindow.ID, nil
}

// hyprland is the path of a socket that answers one question per connection.
type hyprland string

func (h hyprland) close() {}
func (h hyprland) focused() (int, error) {
	c, err := net.Dial("unix", string(h))
	if err != nil {
		return 0, err
	}
	defer c.Close()
	_ = c.SetDeadline(soon())
	if _, err := c.Write([]byte("j/activewindow")); err != nil {
		return 0, err
	}
	b, err := io.ReadAll(c)
	if err != nil {
		return 0, err
	}
	var v struct{ Address string }
	if err := json.Unmarshal(b, &v); err != nil {
		return 0, err
	}
	if v.Address == "" {
		return NoWindow, nil
	}
	id, err := strconv.ParseInt(strings.TrimPrefix(v.Address, "0x"), 16, 64)
	return int(id), err
}

// sway speaks the protocol of i3: a magic word, the length and the kind of message.
type sway struct{ c net.Conn }

const (
	i3Magic   = "i3-ipc"
	i3GetTree = 4
)

type i3Node struct {
	ID                   int
	Focused              bool
	Pid                  int
	Nodes, FloatingNodes []i3Node
}

func (n *i3Node) UnmarshalJSON(b []byte) error {
	var v struct {
		ID       int      `json:"id"`
		Focused  bool     `json:"focused"`
		Pid      int      `json:"pid"`
		Nodes    []i3Node `json:"nodes"`
		Floating []i3Node `json:"floating_nodes"`
	}
	err := json.Unmarshal(b, &v)
	*n = i3Node{v.ID, v.Focused, v.Pid, v.Nodes, v.Floating}
	return err
}

func (n i3Node) focus() int {
	if n.Focused && n.Pid != 0 {
		return n.ID
	}
	for _, c := range append(n.Nodes, n.FloatingNodes...) {
		if id := c.focus(); id != NoWindow {
			return id
		}
	}
	return NoWindow
}

func (s *sway) close() { s.c.Close() }
func (s *sway) focused() (int, error) {
	_ = s.c.SetDeadline(soon())
	ask := append([]byte(i3Magic), make([]byte, 8)...)
	binary.NativeEndian.PutUint32(ask[len(i3Magic)+4:], i3GetTree)
	if _, err := s.c.Write(ask); err != nil {
		return 0, err
	}
	head := make([]byte, len(ask))
	if _, err := io.ReadFull(s.c, head); err != nil {
		return 0, err
	}
	body := make([]byte, binary.NativeEndian.Uint32(head[len(i3Magic):]))
	if _, err := io.ReadFull(s.c, body); err != nil {
		return 0, err
	}
	var root i3Node
	if err := json.Unmarshal(body, &root); err != nil {
		return 0, err
	}
	return root.focus(), nil
}
