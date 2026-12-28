// Package protocol is the conversation with the agent: one JSON object per line, orders on stdin and answers on stdout.
package protocol

import (
	"bufio"
	"encoding/json"
	"io"
	"sync"
)

// Order is what the agent asks for. Op is one of: ventana, soltar, permiso, clic, arrastrar, mover, texto, tecla, scroll, parar, simular, atajos, capturar.
type Order struct {
	Op      string
	ID, N   int
	X, Y    float64
	Dy      int
	Boton   string    // clic: «derecho»; empty is the left one
	Hasta   []float64 // arrastrar: x and y where the button is let go
	Menu    []float64 // left and right sides of the open menu that the target is in
	Ventana []float64 // x, y, width and height of the window, when the pointer gives the focus to what it crosses: it does not leave it
	Salta   bool      // go straight there, without a path
	S       string    // text to write, or «abajo» and «arriba» to simulate keys: the ones of Codigos, or the talk key
	Codigos []int     // simular: the keys
	Limpiar bool      // replace what the field has
	Fin     bool      // write after what the field has
	Aqui    bool      // write at the cursor, without clicking
	Teclas  []string  // keys pressed together
	Seg     float64   // how long to wait for permission
	Hablar  []int     // atajos: codes of the new talk key
	Alto    []int     // atajos: codes of the new stop key
	Si      bool      // capturar: the next keys are a new shortcut; false = not any more
}

// Fields is one line for the agent.
type Fields map[string]any

// Out writes lines. Several goroutines may use it.
type Out struct {
	mu  sync.Mutex
	enc *json.Encoder
}

func NewOut(w io.Writer) *Out { return &Out{enc: json.NewEncoder(w)} }

func (o *Out) Send(f Fields) {
	o.mu.Lock()
	defer o.mu.Unlock()
	_ = o.enc.Encode(f)
}

// Read calls each with every order until the input ends. Lines that are not orders are skipped.
func Read(r io.Reader, each func(Order)) {
	sc := bufio.NewScanner(r)
	sc.Buffer(nil, 1<<20)
	for sc.Scan() {
		var o Order
		if json.Unmarshal(sc.Bytes(), &o) == nil {
			each(o)
		}
	}
}
