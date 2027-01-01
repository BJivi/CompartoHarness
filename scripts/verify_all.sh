#!/usr/bin/env bash
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"
if [[ -x "$HOME/.cargo/bin/rustc" ]]; then export PATH="$HOME/.cargo/bin:$PATH"; fi
PYTHON="${PYTHON:-python3}"
mapfile -t PY_FILES < <(find verifier visualizer tests -type f -name '*.py' ! -path 'tests/fixtures/bad_cc_and_nesting.py' -print | sort)
"$PYTHON" verifier/cc_python.py --files "${PY_FILES[@]}"
"$PYTHON" verifier/cc_native.py --help >/dev/null
"$PYTHON" verifier/cc_cpp.py --files tests/fixtures/cpp/good_circuit.cpp
"$PYTHON" verifier/cc_go.py --files tests/fixtures/go/good_circuit.go
"$PYTHON" verifier/cc_rust.py --files tests/fixtures/rust/good_circuit.rs
if command -v g++ >/dev/null 2>&1; then
  g++ -std=c++17 -Wall -Wextra -Werror -fsyntax-only tests/fixtures/cpp/good_circuit.cpp tests/fixtures/cpp/bad_circuit.cpp
elif command -v clang++ >/dev/null 2>&1; then
  clang++ -std=c++17 -Wall -Wextra -Werror -fsyntax-only tests/fixtures/cpp/good_circuit.cpp tests/fixtures/cpp/bad_circuit.cpp
fi
if command -v go >/dev/null 2>&1; then
  FORMAT_DIFF="$(gofmt -d tests/fixtures/go/good_circuit.go tests/fixtures/go/bad_circuit.go)"
  if [[ -n "$FORMAT_DIFF" ]]; then printf '%s\n' "$FORMAT_DIFF"; exit 1; fi
  GO111MODULE=off go test ./tests/fixtures/go
  GO111MODULE=off go vet ./tests/fixtures/go
fi
if command -v rustc >/dev/null 2>&1; then
  if command -v rustfmt >/dev/null 2>&1; then
    rustfmt --check tests/fixtures/rust/good_circuit.rs tests/fixtures/rust/bad_circuit.rs
  fi
  RUST_OUT="$(mktemp -d)"
  rustc --crate-type lib --deny warnings --emit metadata --out-dir "$RUST_OUT" tests/fixtures/rust/good_circuit.rs
  rustc --crate-type lib --deny warnings --emit metadata --out-dir "$RUST_OUT" tests/fixtures/rust/bad_circuit.rs
  rm -rf "$RUST_OUT"
fi
if command -v node >/dev/null 2>&1; then
  node verifier/cc_js.mjs --files verifier/cc_js.mjs
fi
"$PYTHON" verifier/check_circuit.py --manifest tests/fixtures/valid_manifest.json --repo-root .
"$PYTHON" -m unittest discover -s tests -v
