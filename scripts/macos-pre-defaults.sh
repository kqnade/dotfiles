#!/usr/bin/env bash

set -euo pipefail

[[ "$(uname -s)" == Darwin ]] || exit 0

# TextEdit is sandboxed. mise refuses to write its defaults until the app has
# been launched once and macOS has created ~/Library/Containers/com.apple.TextEdit.
container="${HOME}/Library/Containers/com.apple.TextEdit"
[[ -d "$container" ]] && exit 0

open -gj -b com.apple.TextEdit
for _ in {1..20}; do
  [[ -d "$container" ]] && break
  sleep 0.5
done

killall TextEdit >/dev/null 2>&1 || true

[[ -d "$container" ]] || {
  printf 'TextEdit container was not created; open TextEdit once and rerun bootstrap.\n' >&2
  exit 1
}
