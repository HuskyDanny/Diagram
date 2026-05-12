#!/usr/bin/env bash
# Preflight check for diagram plugin dependencies.
set -euo pipefail

missing=()
command -v rsvg-convert >/dev/null 2>&1 || missing+=("librsvg (rsvg-convert)")
command -v dot          >/dev/null 2>&1 || missing+=("graphviz (dot)")

if (( ${#missing[@]} )); then
  echo "Missing dependencies:" >&2
  for d in "${missing[@]}"; do echo "  - $d" >&2; done
  echo "" >&2
  echo "Install: brew install librsvg graphviz" >&2
  exit 1
fi

echo "rsvg-convert: $(rsvg-convert --version | head -1)"
echo "dot: $(dot -V 2>&1)"
