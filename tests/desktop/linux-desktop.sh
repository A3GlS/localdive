#!/usr/bin/env bash
# Start an X11 desktop with a window manager, a compositor and accessibility. Source this file.
export DISPLAY=:99 XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/tmp/xdg}" QT_ACCESSIBILITY=1
mkdir -p "$XDG_RUNTIME_DIR" && chmod 700 "$XDG_RUNTIME_DIR" 2>/dev/null
Xvfb :99 -screen 0 "${SCREEN:-1920x1080x24}" +extension RANDR +extension Composite >/dev/null 2>&1 &
for _ in $(seq 1 50); do xdpyinfo >/dev/null 2>&1 && break; sleep 0.1; done
eval "$(dbus-launch --sh-syntax)"
openbox >/dev/null 2>&1 &
sleep 0.5
picom --backend xrender >/dev/null 2>&1 &
/usr/libexec/at-spi-bus-launcher --launch-immediately >/dev/null 2>&1 &
sleep 1
