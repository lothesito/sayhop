# What the command says in the terminal, in the language of the person: say "Go is missing. Get it with: %s" "$how"
# English is the source, as in agent/language. What has no translation here stays in English.
spoken="${SAYHOP_LANGUAGE:-$(sed -n 's/.*"language": *"\([a-z]*\)".*/\1/p' "$config/choices.json" 2> /dev/null || true)}"
spoken="${spoken:-$(platform_language)}"

say() {
  local text="$1"; shift
  case "$spoken" in es*) text="$(spanish "$text")" ;; esac
  # shellcheck disable=SC2059
  printf "$text\n" "$@"
}

spanish() {
  case "$1" in
    "Sayhop works on Linux and on macOS.") echo "Sayhop funciona en Linux y en macOS." ;;
    "%s is missing. Get it with: %s") echo "Falta %s. Consíguelo con: %s" ;;
    "Node 22 or newer is missing. Get it with: %s") echo "Falta Node 22 o más nuevo. Consíguelo con: %s" ;;
    "Python 3.11 or newer is missing. Get it with: %s") echo "Falta Python 3.11 o más nuevo. Consíguelo con: %s" ;;
    "The command line tools of Xcode are missing. Get them with: %s") echo "Faltan las herramientas de línea de comandos de Xcode. Consíguelas con: %s" ;;
    "Paste your OpenRouter key (it is not shown; Enter to skip): ") echo "Pega tu llave de OpenRouter (no se muestra; Enter para saltar): " ;;
    "The key is saved.") echo "Llave guardada." ;;
    "There is another %s already: I do not touch it.") echo "Ya existe otro %s: no lo toco." ;;
    "%s is not in your PATH: until it is, use %s instead of sayhop.") echo "%s no está en tu PATH: mientras tanto, usa %s en vez de sayhop." ;;
    "Done. Open it from the menu of programs (Sayhop), or with: sayhop start") echo "Listo. Ábrelo desde el menú de programas (Sayhop) o con: sayhop start" ;;
    "Sayhop was already on: I opened its window.") echo "Sayhop ya estaba encendido: abrí su ventana." ;;
    "Something is missing to turn it on. Run: sayhop check") echo "Falta algo para encender. Corre: sayhop check" ;;
    "It is on. Click the arrow at the top of the screen, in the middle, and talk.") echo "Encendido. Toca la flecha de arriba, en el centro de la pantalla, y habla." ;;
    "Turned off.") echo "Apagado." ;;
    "It was already off.") echo "Ya estaba apagado." ;;
    "It is on.") echo "Encendido." ;;
    "It is off.") echo "Apagado." ;;
    "Use: sayhop [%s]") echo "Uso: sayhop [%s]" ;;
    "It has no icon of its own: brand/icon.svg could not be converted.") echo "Sin ícono propio: no pude convertir brand/icon.svg." ;;
    *) echo "$1" ;;
  esac
}
