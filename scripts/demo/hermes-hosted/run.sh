#!/usr/bin/env bash
set -Eeuo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../../.." && pwd)"

check_harness() {
  local check_dir app_pid
  check_dir="$(mktemp -d)"
  python3 "$SCRIPT_DIR/app.py" --output-dir "$check_dir" --port 18766 &
  app_pid=$!
  trap 'kill "$app_pid" 2>/dev/null || true' RETURN
  for _ in {1..20}; do
    curl -fsS http://127.0.0.1:18766/state >/dev/null 2>&1 && break
    sleep 0.1
  done
  curl -fsS http://127.0.0.1:18766/state | jq -e \
    '.page == "overview" and .dark_mode == false and .accent == "system" and .email_notifications == true' >/dev/null
  curl -fsS -X POST http://127.0.0.1:18766/state \
    -H 'Content-Type: application/json' \
    -d '{"page":"settings","dark_mode":true,"accent":"blue","email_notifications":false}' | jq -e \
    '.page == "settings" and .dark_mode == true and .accent == "blue" and .email_notifications == false' >/dev/null
  curl -fsS -X POST http://127.0.0.1:18766/export | jq -e '.filename == "atlas-report.csv"' >/dev/null
  test -s "$check_dir/atlas-report.csv"
  test "$(wc -l < "$check_dir/events.jsonl")" -eq 2
  kill "$app_pid"
  wait "$app_pid" 2>/dev/null || true
  trap - RETURN
  rm -r "$check_dir"
  printf 'Harness check passed.\n'
}

if [ "${1:-}" = "--check" ]; then
  check_harness
  exit
fi

if [ "${1:-}" != "--job" ]; then
  printf 'Usage: %s --check | --job\n' "$0" >&2
  exit 2
fi

: "${NVIDIA_API_KEY:?NVIDIA_API_KEY is required}"

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y --no-install-recommends \
  ca-certificates chromium curl dbus-x11 ffmpeg fonts-dejavu-core git jq openbox \
  python3 python3-venv ripgrep x11-utils xcompmgr xdotool xterm xvfb

curl -fsSL https://astral.sh/uv/0.9.26/install.sh | sh
export PATH="/root/.local/bin:/opt/demo-venv/bin:$PATH"
uv venv /opt/demo-venv --python python3
uv pip install --python /opt/demo-venv/bin/python "$REPO_ROOT[all]" huggingface_hub

JOB_ROOT="/tmp/hermes-hosted"
RUNS_ROOT="$JOB_ROOT/runs"
OUTPUT_DIR="${OUTPUT_DIR:-$JOB_ROOT/output}"
HERMES_HOME="$JOB_ROOT/hermes-home"
export HERMES_HOME
mkdir -p "$RUNS_ROOT" "$OUTPUT_DIR" "$HERMES_HOME"

curl -fsSL https://hermes-agent.nousresearch.com/install.sh -o "$JOB_ROOT/install-hermes.sh"
bash "$JOB_ROOT/install-hermes.sh" \
  --hermes-home "$HERMES_HOME" \
  --dir "$JOB_ROOT/hermes-agent" \
  --skip-setup --skip-browser --skip-computer-use --no-gateway-service
HERMES_COMMAND="$HERMES_HOME/hermes-agent/.hermes/bin/hermes"
export HERMES_COMMAND
test -x "$HERMES_COMMAND"

cp "$SCRIPT_DIR/hermes-config.yaml" "$HERMES_HOME/config.yaml"
mkdir -p "$HERMES_HOME/plugins/localdive"
cp -r "$REPO_ROOT/integrations/hermes/." "$HERMES_HOME/plugins/localdive/"
sed "s|__LOCALDIVE_COMMAND__|/opt/demo-venv/bin/localdive|" \
  "$SCRIPT_DIR/mcp.json" > "$HERMES_HOME/plugins/localdive/mcp.json"
"$HERMES_COMMAND" plugins enable localdive --no-allow-tool-override

export XDG_CONFIG_HOME="$JOB_ROOT/config"
export XDG_RUNTIME_DIR="$JOB_ROOT/runtime"
export LOCALDIVE_HOSTED_CONSENT=1
mkdir -p "$XDG_CONFIG_HOME/localdive" "$XDG_RUNTIME_DIR"
chmod 700 "$XDG_RUNTIME_DIR"
cp "$SCRIPT_DIR/localdive-config.toml" "$XDG_CONFIG_HOME/localdive/config.toml"

export DISPLAY=:99
Xvfb "$DISPLAY" -screen 0 1920x1080x24 -nolisten tcp -maxclients 512 +extension BIG-REQUESTS \
  > "$JOB_ROOT/xvfb.log" 2>&1 &
XVFB_PID=$!
for _ in {1..30}; do
  xdpyinfo -display "$DISPLAY" >/dev/null 2>&1 && break
  sleep 0.2
done
xdpyinfo -display "$DISPLAY" >/dev/null
openbox > "$JOB_ROOT/openbox.log" 2>&1 &
OPENBOX_PID=$!
xcompmgr -a > "$JOB_ROOT/xcompmgr.log" 2>&1 &
COMPOSITOR_PID=$!
trap 'kill "$COMPOSITOR_PID" "$OPENBOX_PID" "$XVFB_PID" 2>/dev/null || true' EXIT

printf '# Hermes hosted demo runs\n\n' > "$OUTPUT_DIR/RUNS.md"
printf '| Run | Task 1 | Task 2 | Hermes exits | Result |\n|---:|---|---|---|---|\n' >> "$OUTPUT_DIR/RUNS.md"
pass_count=0
published=""
task_prompt_1='Open the Atlas settings, switch to dark mode, set the accent to blue and turn off email notifications.'
task_prompt_2='Export the report as CSV and tell me the file name.'

wait_for_file() {
  local path="$1" attempts="${2:-600}"
  for ((index = 0; index < attempts; index++)); do
    [ -e "$path" ] && return 0
    sleep 0.5
  done
  return 1
}

for run_number in 1 2 3 4 5; do
  run_dir="$RUNS_ROOT/run-$run_number"
  control_dir="$run_dir/control"
  mkdir -p "$control_dir"
  cp "$SCRIPT_DIR/AGENTS.md" "$run_dir/AGENTS.md"
  python3 "$SCRIPT_DIR/app.py" --output-dir "$run_dir" > "$run_dir/app.log" 2>&1 &
  APP_PID=$!
  wait_for_file "$run_dir/state.json" 40

  chromium --no-sandbox --disable-gpu --disable-dev-shm-usage --no-first-run \
    --app=http://127.0.0.1:8766 --user-data-dir="$run_dir/chromium" \
    > "$run_dir/chromium.log" 2>&1 &
  BROWSER_PID=$!
  CONTROL_DIR="$control_dir" DEMO_WORKDIR="$run_dir" xterm -title "Hermes Agent" -fa Monospace -fs 12 \
    -bg '#11151c' -fg '#edf1f7' -geometry 118x55+0+0 \
    -e bash "$SCRIPT_DIR/terminal.sh" > "$run_dir/xterm.log" 2>&1 &
  TERMINAL_PID=$!

  terminal_window=""
  browser_window=""
  for _ in {1..60}; do
    terminal_window="$(xdotool search --name '^Hermes Agent$' 2>/dev/null | head -1 || true)"
    browser_window="$(xdotool search --name 'Atlas Workspace' 2>/dev/null | head -1 || true)"
    [ -n "$terminal_window" ] && [ -n "$browser_window" ] && break
    sleep 0.25
  done
  test -n "$terminal_window"
  test -n "$browser_window"
  xdotool windowsize "$terminal_window" 960 1026 windowmove "$terminal_window" 0 0
  xdotool windowsize "$browser_window" 960 1026 windowmove "$browser_window" 960 0
  sleep 2

  recording_started="$(date +%s.%N)"
  printf '%s\n' "$recording_started" > "$run_dir/recording-started.txt"
  ffmpeg -y -nostdin -loglevel error -f x11grab -framerate 30 -video_size 1920x1080 \
    -i "$DISPLAY" \
    -vf "drawbox=x=0:y=1026:w=1920:h=54:color=0x0b0f16@0.96:t=fill,drawtext=fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf:text='Hosted test mode\\: models run through an API (NVIDIA Build). localdive aims to run fully local.':fontcolor=white:fontsize=24:x=(w-text_w)/2:y=1040" \
    -c:v libx264 -preset medium -crf 26 -pix_fmt yuv420p -r 30 "$run_dir/take.mp4" &
  FFMPEG_PID=$!
  sleep 1

  xdotool windowactivate --sync "$terminal_window"
  date +%s.%N > "$run_dir/task-1-started.txt"
  xdotool type --window "$terminal_window" --delay 22 -- "$task_prompt_1"
  xdotool key --window "$terminal_window" Return
  task1_wait=pass
  wait_for_file "$control_dir/task-1.done" 600 || task1_wait=timeout
  date +%s.%N > "$run_dir/task-1-ended.txt"
  task1_gate=fail
  if [ "$task1_wait" = pass ] && jq -e \
    '.dark_mode == true and .accent == "blue" and .email_notifications == false' \
    "$run_dir/state.json" >/dev/null; then
    task1_gate=pass
  fi

  xdotool windowactivate --sync "$terminal_window"
  date +%s.%N > "$run_dir/task-2-started.txt"
  xdotool type --window "$terminal_window" --delay 22 -- "$task_prompt_2"
  xdotool key --window "$terminal_window" Return
  task2_wait=pass
  wait_for_file "$control_dir/task-2.done" 600 || task2_wait=timeout
  date +%s.%N > "$run_dir/task-2-ended.txt"
  task2_gate=fail
  if [ "$task2_wait" = pass ] && jq -e '.export_filename == "atlas-report.csv"' \
    "$run_dir/state.json" >/dev/null && test -s "$run_dir/atlas-report.csv"; then
    task2_gate=pass
  fi

  sleep 1
  kill -INT "$FFMPEG_PID" 2>/dev/null || true
  wait "$FFMPEG_PID" 2>/dev/null || true
  kill "$TERMINAL_PID" "$BROWSER_PID" "$APP_PID" 2>/dev/null || true
  wait "$TERMINAL_PID" "$BROWSER_PID" "$APP_PID" 2>/dev/null || true

  exit1="$(cat "$control_dir/task-1.exit" 2>/dev/null || printf timeout)"
  exit2="$(cat "$control_dir/task-2.exit" 2>/dev/null || printf timeout)"
  result=fail
  if [ "$task1_gate" = pass ] && [ "$task2_gate" = pass ] && [ "$exit1" = 0 ] && [ "$exit2" = 0 ]; then
    result=pass
    pass_count=$((pass_count + 1))
    if [ -z "$published" ]; then
      published="$run_dir/take.mp4"
    fi
  fi
  if [ "$result" = fail ]; then
    if rg -q 'HTTP 429|rate.limit' "$control_dir"/task-*.output 2>/dev/null; then
      result='fail: NVIDIA Build HTTP 429'
    elif rg -q 'HTTP 4[0-9][0-9]|ProviderError' "$control_dir"/task-*.output 2>/dev/null; then
      result='fail: NVIDIA Build API error'
    else
      result='fail: state gate'
    fi
  fi
  printf '| %s | %s | %s | %s / %s | %s |\n' \
    "$run_number" "$task1_gate" "$task2_gate" "$exit1" "$exit2" "$result" >> "$OUTPUT_DIR/RUNS.md"
done

printf '\nPass rate: %s/5.\n' "$pass_count" >> "$OUTPUT_DIR/RUNS.md"
if [ -z "$published" ]; then
  printf '\nFailure: NVIDIA Build did not complete the gated take.\n' >> "$OUTPUT_DIR/RUNS.md"
  if [ "${UPLOAD_RESULTS:-1}" = 1 ]; then
    hf upload mertkayacs/localdive-e2e-results "$OUTPUT_DIR" "hermes-hosted/${LOCALDIVE_RUN_ID:-unlabeled}" \
      --repo-type dataset --private --commit-message "Add Hermes hosted demo failure"
  fi
  exit 1
fi

cp "$published" "$OUTPUT_DIR/hermes-hosted-v1.mp4"
published_dir="$(dirname "$published")"
python3 "$SCRIPT_DIR/contact_sheets.py" \
  --events "$published_dir/events.jsonl" \
  --recording-started "$published_dir/recording-started.txt" \
  --video "$OUTPUT_DIR/hermes-hosted-v1.mp4" \
  --output-dir "$OUTPUT_DIR/contact-sheets"
ffmpeg -y -nostdin -loglevel error -i "$OUTPUT_DIR/hermes-hosted-v1.mp4" -t 20 \
  -vf 'fps=10,scale=1280:-2:flags=lanczos' -loop 0 -c:v libwebp -quality 62 \
  "$OUTPUT_DIR/hermes-hosted-v1.webp"
ffmpeg -y -nostdin -loglevel error -ss 3 -i "$OUTPUT_DIR/hermes-hosted-v1.mp4" -frames:v 1 \
  "$OUTPUT_DIR/hermes-hosted-v1-poster.png"

duration="$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$OUTPUT_DIR/hermes-hosted-v1.mp4")"
task1_duration="$(awk -v start="$(cat "$published_dir/task-1-started.txt")" -v end="$(cat "$published_dir/task-1-ended.txt")" 'BEGIN {printf "%.3f", end-start}')"
task2_duration="$(awk -v start="$(cat "$published_dir/task-2-started.txt")" -v end="$(cat "$published_dir/task-2-ended.txt")" 'BEGIN {printf "%.3f", end-start}')"
video_bytes="$(stat -c %s "$OUTPUT_DIR/hermes-hosted-v1.mp4")"
webp_bytes="$(stat -c %s "$OUTPUT_DIR/hermes-hosted-v1.webp")"
test "$video_bytes" -lt 25000000
test "$webp_bytes" -lt 6000000
jq -n \
  --arg run_id "${LOCALDIVE_RUN_ID:-unlabeled}" \
  --arg hermes_model "qwen/qwen4-35b-a3b" \
  --arg brain_model "qwen/qwen4-35b-a3b" \
  --arg eyes_model "nvidia/nemotron-3.5-super-vl-120b-a12b" \
  --arg decider_model "nvidia/nemotron-3.5-decision-8b" \
  --arg duration_seconds "$duration" \
  --arg task1_seconds "$task1_duration" \
  --arg task2_seconds "$task2_duration" \
  --argjson passing_runs "$pass_count" \
  '{run_id: $run_id, models: {hermes: $hermes_model, brain: $brain_model, eyes: $eyes_model, decider: $decider_model}, pass_rate: {passed: $passing_runs, total: 5}, durations: {published_seconds: ($duration_seconds | tonumber), task_1_seconds: ($task1_seconds | tonumber), task_2_seconds: ($task2_seconds | tonumber)}}' \
  > "$OUTPUT_DIR/manifest.json"

QUALITY_TOOLS_DIR="${QUALITY_TOOLS_DIR:-/quality-tools}"
"$QUALITY_TOOLS_DIR/blankscan.sh" "$OUTPUT_DIR/hermes-hosted-v1.mp4" left | tee "$OUTPUT_DIR/blankscan.txt"
"$QUALITY_TOOLS_DIR/themeband.sh" "$OUTPUT_DIR/hermes-hosted-v1.mp4" | tee "$OUTPUT_DIR/themeband.txt"
if [ "${UPLOAD_RESULTS:-1}" = 1 ]; then
  hf upload mertkayacs/localdive-e2e-results "$OUTPUT_DIR" "hermes-hosted/${LOCALDIVE_RUN_ID:-unlabeled}" \
    --repo-type dataset --private --commit-message "Add Hermes hosted demo"
fi
