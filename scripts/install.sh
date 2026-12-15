#!/bin/sh
set -eu

case "$(uname -s)" in
  Darwin|Linux) ;;
  *)
    printf '%s\n' 'This installer supports macOS and Linux.' >&2
    exit 1
    ;;
esac

if ! command -v uv >/dev/null 2>&1; then
  if ! command -v curl >/dev/null 2>&1; then
    printf '%s\n' 'curl is required to install uv.' >&2
    exit 1
  fi
  curl -LsSf https://astral.sh/uv/install.sh | sh
  if [ -d "$HOME/.local/bin" ]; then
    PATH="$HOME/.local/bin:$PATH"
  fi
  if [ -d "$HOME/.cargo/bin" ]; then
    PATH="$HOME/.cargo/bin:$PATH"
  fi
  export PATH
fi

if ! command -v uv >/dev/null 2>&1; then
  printf '%s\n' 'uv was installed but is not on PATH. Open a new shell and try again.' >&2
  exit 1
fi

if [ "${LOCALDIVE_SPEC:-}" != "" ]; then
  spec=$LOCALDIVE_SPEC
else
  if ! command -v curl >/dev/null 2>&1; then
    printf '%s\n' 'curl is required to check the localdive package source.' >&2
    exit 1
  fi
  if curl -sf https://pypi.org/pypi/localdive/json >/dev/null 2>&1; then
    spec='localdive[all]'
  else
    spec='localdive[all] @ git+https://github.com/EschatiaLabs/localdive'
  fi
fi

uv tool install "$spec"
printf '\nNext: localdive setup\n'
