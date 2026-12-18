#!/usr/bin/env bash
# Local Xvfb fallback take for the hosted demo lane.
# Remote routes (HF Jobs, Modal) were blocked at the account layer on 2026-12-19
# (HTTP 402 and a workspace spend limit), and this host has no sudo for the full
# GUI stack, so the take runs locally with Xvfb and is labelled "localdive CLI".
# Hermes is not used in this take.
set -Eeuo pipefail

LANE_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/../../../.." && pwd)"
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"
SCRATCH="$LANE_ROOT/scratch/fallback-$(date +%H%M%S)"
RUN_DIR="$SCRATCH/run-1"
MEDIA_DIR="${MEDIA_DIR:-/home/mert/projects/localdive-hq/media/hermes-hosted}"
CHROME="${CHROME:-/home/mert/.cache/ms-playwright/chromium-1255/chrome-linux64/chrome}"
XTERM_BIN="${XTERM_BIN:-$REPO_ROOT/.demo-packages/root/usr/bin/xterm}"
LOCALDIVE_BIN="$REPO_ROOT/.venv/bin/localdive"
CAPTION='Hosted test mode\: models run through an API (NVIDIA Build). localdive aims to run fully local. Take: localdive CLI.'

: "${NVIDIA_API_KEY:?NVIDIA_API_KEY is required}"

mkdir -p "$RUN_DIR/control" "$SCRATCH/config/localdive" "$SCRATCH/runtime" "$MEDIA_DIR"
cp "$SCRIPT_DIR/localdive-config.toml" "$SCRATCH/config/localdive/config.toml"
export XDG_CONFIG_HOME="$SCRATCH/config"
export XDG_RUNTIME_DIR="$SCRATCH/runtime"
export DISPLAY=:99
export SHELL=/bin/bash
# Qt xcb plugin needs libxcb-cursor0, which this host lacks. Use the deb the lane
# downloaded into .demo-packages instead of system packages (no sudo here).
export LD_LIBRARY_PATH="$REPO_ROOT/.demo-packages/root/usr/lib/x86_64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
chmod 700 "$SCRATCH/runtime"

Xvfb "$DISPLAY" -screen 0 1920x1080x24 -nolisten tcp -maxclients 512 +extension BIG-REQUESTS \
  > "$SCRATCH/xvfb.log" 2>&1 &
XVFB_PID=$!
for _ in {1..50}; do
  [ -S /tmp/.X11-unix/X99 ] && break
  sleep 0.2
done
[ -S /tmp/.X11-unix/X99 ]

python3 "$SCRIPT_DIR/app.py" --output-dir "$RUN_DIR" > "$RUN_DIR/app.log" 2>&1 &
APP_PID=$!
for _ in {1..40}; do
  curl -fsS http://127.0.0.1:8766/state >/dev/null 2>&1 && break
  sleep 0.1
done
curl -fsS http://127.0.0.1:8766/state >/dev/null

"$CHROME" --no-sandbox --disable-gpu --disable-dev-shm-usage --no-first-run \
  --app=http://127.0.0.1:8766 --user-data-dir="$RUN_DIR/chrome" \
  --window-size=960,1026 --window-position=960,0 --window-title="Atlas Workspace" \
  > "$RUN_DIR/chrome.log" 2>&1 &
CHROME_PID=$!

sleep 3

export CONTROL_DIR="$RUN_DIR/control"
export DEMO_WORKDIR="$RUN_DIR"
"$XTERM_BIN" -title "localdive CLI" -fa Monospace -fs 12 \
  -bg '#11151c' -fg '#edf1f7' -geometry 118x55+0+0 \
  -e bash "$SCRIPT_DIR/terminal-local.sh" "$LOCALDIVE_BIN" \
  > "$RUN_DIR/xterm.log" 2>&1 &
XTERM_PID=$!

sleep 2

recording_started="$(date +%s.%N)"
printf '%s\n' "$recording_started" > "$RUN_DIR/recording-started.txt"
ffmpeg -y -nostdin -loglevel error -f x11grab -framerate 30 -video_size 1920x1080 \
  -i "$DISPLAY" \
  -vf "drawbox=x=0:y=1026:w=1920:h=54:color=0x0b0f16@0.96:t=fill,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='${CAPTION}':fontcolor=white:fontsize=20:x=(w-text_w)/2:y=1042" \
  -c:v libx264 -preset medium -crf 26 -pix_fmt yuv420p -r 30 "$RUN_DIR/take.mp4" &
FFMPEG_PID=$!

wait_for_file() {
  local path="$1" attempts="${2:-840}"
  for ((index = 0; index < attempts; index++)); do
    [ -e "$path" ] && return 0
    sleep 0.5
  done
  return 1
}

wait_for_file "$RUN_DIR/control/task-1.done" || printf 'task 1 timed out\n' > "$RUN_DIR/control/timeout.txt"
date +%s.%N > "$RUN_DIR/task-1-ended.txt"
wait_for_file "$RUN_DIR/control/task-2.done" || printf 'task 2 timed out\n' > "$RUN_DIR/control/timeout.txt"
date +%s.%N > "$RUN_DIR/task-2-ended.txt"

sleep 1
kill -INT "$FFMPEG_PID" 2>/dev/null || true
wait "$FFMPEG_PID" 2>/dev/null || true
kill "$XTERM_PID" "$CHROME_PID" "$APP_PID" "$XVFB_PID" 2>/dev/null || true

task1_gate=fail
task2_gate=fail
if jq -e '.dark_mode == true and .accent == "blue" and .email_notifications == false' \
  "$RUN_DIR/state.json" >/dev/null 2>&1; then
  task1_gate=pass
fi
if jq -e '.export_filename == "atlas-report.csv"' "$RUN_DIR/state.json" >/dev/null 2>&1 \
  && test -s "$RUN_DIR/atlas-report.csv"; then
  task2_gate=pass
fi

cp "$RUN_DIR/take.mp4" "$MEDIA_DIR/localdive-cli-fallback-v1.mp4"
ffmpeg -y -nostdin -loglevel error -i "$MEDIA_DIR/localdive-cli-fallback-v1.mp4" -t 20 \
  -vf 'fps=10,scale=1280:-2:flags=lanczos' -loop 0 -c:v libwebp -quality 62 \
  "$MEDIA_DIR/localdive-cli-fallback-v1.webp"
ffmpeg -y -nostdin -loglevel error -ss 3 -i "$MEDIA_DIR/localdive-cli-fallback-v1.mp4" -frames:v 1 \
  "$MEDIA_DIR/localdive-cli-fallback-v1-poster.png"

duration="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$MEDIA_DIR/localdive-cli-fallback-v1.mp4")"
task1_duration="null"
task2_duration="null"
if [ -f "$RUN_DIR/task-1-ended.txt" ]; then
  task1_duration="$(awk -v start="$recording_started" -v end="$(cat "$RUN_DIR/task-1-ended.txt")" 'BEGIN {printf "%.3f", end-start}')"
fi
if [ -f "$RUN_DIR/task-2-ended.txt" ]; then
  task2_duration="$(awk -v start="$recording_started" -v end="$(cat "$RUN_DIR/task-2-ended.txt")" 'BEGIN {printf "%.3f", end-start}')"
fi

jq -n \
  --arg run_id "localdive-cli-fallback-$(date -u +%Y%m%dT%H%M%SZ)" \
  --arg label "localdive CLI fallback take, not Hermes" \
  --arg brain_model "qwen/qwen4-35b-a3b" \
  --arg eyes_model "nvidia/nemotron-3.5-super-vl-120b-a12b" \
  --arg decider_model "qwen/qwen4-35b-a3b" \
  --arg duration_seconds "$duration" \
  --arg task1_duration "$task1_duration" \
  --arg task2_duration "$task2_duration" \
  --arg task1_gate "$task1_gate" \
  --arg task2_gate "$task2_gate" \
  '{run_id: $run_id, label: $label, hermes: "not used in this take", models: {brain: $brain_model, eyes: $eyes_model, decider: $decider_model}, gates: {task_1: $task1_gate, task_2: $task2_gate}, durations: {published_seconds: ($duration_seconds | tonumber), task_1_seconds: ($task1_duration | tonumber), task_2_seconds: ($task2_duration | tonumber)}}' \
  > "$MEDIA_DIR/manifest.json"

if [ -x /home/mert/projects/localdive-hq/tools/blankscan.sh ]; then
  /home/mert/projects/localdive-hq/tools/blankscan.sh "$MEDIA_DIR/localdive-cli-fallback-v1.mp4" left \
    > "$MEDIA_DIR/blankscan.txt" 2>&1 || true
fi
if [ -x /home/mert/projects/localdive-hq/tools/themeband.sh ]; then
  /home/mert/projects/localdive-hq/tools/themeband.sh "$MEDIA_DIR/localdive-cli-fallback-v1.mp4" \
    > "$MEDIA_DIR/themeband.txt" 2>&1 || true
fi

printf 'gates: task1=%s task2=%s\n' "$task1_gate" "$task2_gate"
printf 'media written to %s\n' "$MEDIA_DIR"