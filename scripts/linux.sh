# How Sayhop is installed and kept running on Linux: a systemd user unit and an entry in the program menu.
unit=sayhop
platform_language() { echo "${LC_ALL:-${LC_MESSAGES:-${LANG:-}}}"; }
platform_get() {
  if has pacman; then case "$1" in node) echo "sudo pacman -S nodejs" ;; *) echo "sudo pacman -S $1" ;; esac
  elif has dnf; then case "$1" in go) echo "sudo dnf install golang" ;; node) echo "sudo dnf install nodejs" ;; *) echo "sudo dnf install $1" ;; esac
  else case "$1" in go) echo "https://go.dev/dl" ;; node) echo "https://nodejs.org/en/download" ;; *) echo "$1" ;; esac; fi
}
platform_tools() { :; }  # the rest of what it needs is in `sayhop check`
platform_setup() { :; }
platform_install() {
  local menu="$HOME/.local/share/applications/sayhop.desktop" icon="$HOME/.local/share/icons/hicolor/scalable/apps/sayhop.svg"
  mkdir -p "${menu%/*}" "${icon%/*}"; cp "$here/brand/icon.svg" "$icon"
  printf '[Desktop Entry]\nType=Application\nName=Sayhop\nComment=Say it, and it hops to it\nComment[es]=Dilo y lo hace\nExec="%s" start\nIcon=sayhop\nCategories=Utility;\n' "$here/sayhop" > "$menu"
}
platform_running() { systemctl --user is-active --quiet "$unit"; }
platform_notify() { notify-send -i sayhop Sayhop "$1" || true; }
platform_start() {
  systemctl --user reset-failed "$unit" 2> /dev/null || true
  local env=() v
  for v in $(compgen -e SAYHOP_ || true); do env+=("--setenv=$v"); done
  # keys that live in the environment go by name, so their value never shows in a command line
  for v in $(cd "$agent" && python3 -c 'import providers; print(*{providers.config(r).get("key_env") or "" for r in providers.NEEDED})'); do [ -z "${!v:-}" ] || env+=("--setenv=$v"); done
  systemd-run --user --quiet --collect --unit="$unit" --property=Restart=on-failure --property=RestartSec=2 --working-directory="$agent" "${env[@]}" python3 -u -m sayhop
}
platform_stop() { systemctl --user stop "$unit"; }
platform_log() { journalctl --user -u "$unit" -n "$1" --no-pager -o cat; }
