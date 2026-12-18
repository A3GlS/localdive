#!/usr/bin/env bash
set -uo pipefail

cd "$DEMO_WORKDIR"

run_prompt() {
  local number="$1"
  local prompt
  printf '\nYou: '
  IFS= read -r prompt
  printf '\nHermes:\n'
  OPENAI_API_KEY="$NVIDIA_API_KEY" \
    OPENAI_BASE_URL="https://integrate.api.nvidia.com/v1" \
    "$HERMES_COMMAND" --provider custom -m qwen/qwen4-35b-a3b -z "$prompt" 2>&1 | \
    tee "$CONTROL_DIR/task-${number}.output"
  printf '%s\n' "${PIPESTATUS[0]}" > "$CONTROL_DIR/task-${number}.exit"
  touch "$CONTROL_DIR/task-${number}.done"
}

printf 'Hermes Agent with localdive\n'
printf 'Atlas is open on the right.\n'
run_prompt 1
run_prompt 2
printf '\nDemo complete.\n'
touch "$CONTROL_DIR/terminal.done"
sleep 3
