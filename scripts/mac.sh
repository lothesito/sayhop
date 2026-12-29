# How Sayhop is installed and kept running on macOS: a small app in ~/Applications, so that the permissions belong to Sayhop and not to the terminal.
app="$HOME/Applications/Sayhop.app"; log="$HOME/Library/Logs/Sayhop.log"; pid_file="$HOME/Library/Application Support/Sayhop/pid"
platform_language() { defaults read -g AppleLanguages 2> /dev/null | sed -n 's/[^a-z]*\([a-z]*\).*/\1/p' | grep -m 1 . || echo "${LANG:-}"; }
platform_get() { echo "brew install $1"; }
platform_tools() {
  xcode-select -p > /dev/null 2>&1 || lack "The command line tools of Xcode are missing. Get them with: %s" "xcode-select --install"
  python3 -c 'import sys; sys.exit(sys.version_info < (3, 11))' 2> /dev/null || lack "Python 3.11 or newer is missing. Get it with: %s" "brew install python"
}
platform_setup() {
  [ -x "$here/.venv/bin/python" ] || python3 -m venv "$here/.venv"
  "$here/.venv/bin/python" -m pip install --quiet --disable-pip-version-check -r "$here/scripts/requirements-mac.txt"
}
platform_install() {
  local bin="$app/Contents/MacOS" new; new="$(mktemp -d)"
  # Permissions are tied to the signature of the app, so it is only replaced when the launcher changes
  clang -Os -Wall -DSAYHOP_HOME="\"$here\"" -framework CoreFoundation -o "$new/Sayhop" "$here/scripts/mac-launcher.c"
  if [ -x "$bin/Sayhop" ] && cmp -s "$new/Sayhop" "$app/Contents/Resources/launcher.orig"; then rm -r "$new"; return; fi
  mkdir -p "$bin" "$app/Contents/Resources"; cp "$here/scripts/Info.plist" "$app/Contents/Info.plist"
  cp "$new/Sayhop" "$app/Contents/Resources/launcher.orig"; mv "$new/Sayhop" "$bin/Sayhop"; rm -r "$new"
  icon "$app/Contents/Resources/Sayhop.icns" || say "It has no icon of its own: brand/icon.svg could not be converted."
  codesign --force --sign - --identifier app.sayhop "$app"
}
icon() {
  local d s; d="$(mktemp -d)/Sayhop.iconset"; mkdir -p "$d"
  qlmanage -t -s 1024 -o "$d/.." "$here/brand/icon.svg" > /dev/null 2>&1 || return 1
  for s in 16 32 128 256 512; do
    sips -z "$s" "$s" "$d/../icon.svg.png" --out "$d/icon_${s}x${s}.png" > /dev/null
    sips -z "$((s * 2))" "$((s * 2))" "$d/../icon.svg.png" --out "$d/icon_${s}x${s}@2x.png" > /dev/null
  done
  iconutil -c icns -o "$1" "$d"
}
platform_running() { [ -s "$pid_file" ] && kill -0 "$(cat "$pid_file")" 2> /dev/null; }
platform_notify() { osascript -e 'on run a' -e 'display notification (item 1 of a) with title "Sayhop"' -e 'end run' "$1" || true; }
platform_start() {
  local env=() v
  for v in $(compgen -e SAYHOP_ || true); do env+=(--env "$v=${!v}"); done
  open -g ${env[@]+"${env[@]}"} "$app"
}
platform_stop() { kill "$(cat "$pid_file")"; }
platform_log() { tail -n "$1" "$log"; }
