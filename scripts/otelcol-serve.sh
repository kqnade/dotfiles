#!/usr/bin/env bash

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd -P)"
readonly SCRIPT_DIR
# shellcheck source=scripts/lib/runtime.sh
source "$SCRIPT_DIR/lib/runtime.sh"

DOTFILES_ROOT="$(dotfiles_resolve_root)"
readonly DOTFILES_ROOT
export DOTFILES_ROOT

readonly CONFIG="${XDG_CONFIG_HOME:-${HOME}/.config}/otelcol/config.yaml"
readonly RUNTIME_CONFIG="${HOME}/.config/dotfiles/client-runtime.sh"
MISE_BIN="$(dotfiles_mise_bin)"
readonly MISE_BIN

# A bounded wait exits non-zero so launchd and systemd record the failure and
# apply their restart policy. 1Password may still be locked right after login.
wait_attempts="${OTELCOL_WAIT_ATTEMPTS:-6}"
wait_interval="${OTELCOL_WAIT_INTERVAL_SECONDS:-10}"
[[ "$wait_attempts" =~ ^[1-9][0-9]*$ ]] ||
  dotfiles_die "OTELCOL_WAIT_ATTEMPTS must be a positive integer"
[[ "$wait_interval" =~ ^[0-9]+$ ]] ||
  dotfiles_die "OTELCOL_WAIT_INTERVAL_SECONDS must be a non-negative integer"
readonly wait_attempts wait_interval

[[ -r "$RUNTIME_CONFIG" ]] ||
  dotfiles_die "client runtime configuration is missing; apply the managed dotfiles first"
# shellcheck source=/dev/null
source "$RUNTIME_CONFIG"
readonly reference="${DOTFILES_OP_NEW_RELIC_REF:-}"
[[ "$reference" == op://* ]] ||
  dotfiles_die "the New Relic 1Password reference is missing or invalid"

# WSL reaches the Windows 1Password app through the managed proxy.
op_command() {
  if [[ -x "${HOME}/.local/bin/op" ]]; then
    printf '%s\n' "${HOME}/.local/bin/op"
  else
    "$MISE_BIN" -C "$DOTFILES_ROOT" which op
  fi
}

attempt=1
while true; do
  otelcol=""
  key=""
  if [[ ! -s "$CONFIG" ]]; then
    reason="the configuration is missing: $CONFIG"
  elif ! otelcol="$("$MISE_BIN" -C "$DOTFILES_ROOT" which otelcol-contrib)" ||
    [[ -z "$otelcol" ]]; then
    reason="otelcol-contrib is not available"
  elif ! op_bin="$(op_command)" || [[ -z "$op_bin" ]]; then
    reason="the 1Password CLI is not available"
  elif ! key="$("$op_bin" read "$reference")"; then
    reason="the New Relic license key could not be read from 1Password"
  elif [[ -z "${key//[[:space:]]/}" ]]; then
    reason="the New Relic license key is empty"
  else
    break
  fi

  printf 'otelcol: waiting because %s\n' "$reason" >&2
  if ((attempt >= wait_attempts)); then
    printf 'otelcol: prerequisites were not ready within %s attempts\n' "$wait_attempts" >&2
    exit 1
  fi
  sleep "$wait_interval"
  attempt=$((attempt + 1))
done

NEW_RELIC_LICENSE_KEY="$key" exec "$otelcol" "--config=file:${CONFIG}"
