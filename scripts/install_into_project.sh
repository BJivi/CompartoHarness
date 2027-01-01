#!/usr/bin/env bash
set -euo pipefail
HARNESS_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
TARGET="${1:-.}"
INSTRUCTIONS="${2:-AGENTS.md}"
mkdir -p "$TARGET/$(dirname "$INSTRUCTIONS")"
DEST="$TARGET/$INSTRUCTIONS"
START='<!-- func-circuit:start -->'
END='<!-- func-circuit:end -->'
SNIPPET="$HARNESS_ROOT/templates/AGENTS.snippet.md"
if [[ -f "$DEST" ]]; then
  TEMP="$(mktemp)"
  awk -v start="$START" -v end="$END" 'BEGIN { skip=0 } $0 == start { skip=1; next } $0 == end { skip=0; next } !skip { print }' "$DEST" > "$TEMP"
  cat "$TEMP" > "$DEST"
  rm -f "$TEMP"
else
  : > "$DEST"
fi
printf '\n' >> "$DEST"
cat "$SNIPPET" >> "$DEST"
printf 'Wired function-circuit rules into %s\n' "$DEST"
