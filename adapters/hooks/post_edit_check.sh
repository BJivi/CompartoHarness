#!/usr/bin/env bash
set -euo pipefail
ROOT="${FUNC_CIRCUIT_ROOT:-.func-circuit}"
MANIFEST="${CIRCUIT_MANIFEST:-circuit.manifest.json}"
PYTHON="${PYTHON:-python3}"
FILES=("$@")
PY_FILES=()
JS_FILES=()
CPP_FILES=()
GO_FILES=()
RUST_FILES=()
for file in "${FILES[@]}"; do
  case "$file" in
    *.py) PY_FILES+=("$file") ;;
    *.js|*.jsx|*.mjs|*.cjs|*.ts|*.tsx) JS_FILES+=("$file") ;;
    *.cpp|*.cc|*.cxx|*.hpp|*.hh|*.hxx|*.h) CPP_FILES+=("$file") ;;
    *.go) GO_FILES+=("$file") ;;
    *.rs) RUST_FILES+=("$file") ;;
  esac
done
if ((${#PY_FILES[@]})); then
  "$PYTHON" "$ROOT/verifier/cc_python.py" --files "${PY_FILES[@]}"
fi
if ((${#JS_FILES[@]})); then
  node "$ROOT/verifier/cc_js.mjs" --files "${JS_FILES[@]}"
fi
if ((${#CPP_FILES[@]})); then "$PYTHON" "$ROOT/verifier/cc_cpp.py" --files "${CPP_FILES[@]}"; fi
if ((${#GO_FILES[@]})); then "$PYTHON" "$ROOT/verifier/cc_go.py" --files "${GO_FILES[@]}"; fi
if ((${#RUST_FILES[@]})); then "$PYTHON" "$ROOT/verifier/cc_rust.py" --files "${RUST_FILES[@]}"; fi
if [[ -f "$MANIFEST" ]]; then
  "$PYTHON" "$ROOT/verifier/check_circuit.py" --manifest "$MANIFEST" --repo-root .
  "$PYTHON" "$ROOT/visualizer/build_html.py" --manifest "$MANIFEST" --out circuit-diagram.html
fi
