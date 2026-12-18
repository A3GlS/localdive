#!/usr/bin/env bash
set -uo pipefail

cd "$DEMO_WORKDIR"

LOCALDIVE_BIN="$1"

run_cmd() {
  local number="$1"
  local prompt="$2"
  printf '\nYou: %s\n' "$prompt"
  printf '\nlocaldive:\n'
  "$LOCALDIVE_BIN" run --yolo "$prompt" 2>&1 | tee "$CONTROL_DIR/task-${number}.output"
  printf '%s\n' "${PIPESTATUS[0]}" > "$CONTROL_DIR/task-${number}.exit"
  touch "$CONTROL_DIR/task-${number}.done"
}

printf 'localdive CLI, hosted test mode fallback (this take is not Hermes)\n'
printf 'Atlas is open on the right.\n'
run_cmd 1 'Open the Atlas settings, switch to dark mode, set the accent to blue and turn off email notifications.'
run_cmd 2 'Export the report as CSV and tell me the file name.'
printf '\nDemo complete.\n'
touch "$CONTROL_DIR/terminal.done"
sleep 3