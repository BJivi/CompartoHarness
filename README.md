# CompartoHarness
Function-level compartmentalization harness for coding agents and CI.
Zero mandatory runtime dependencies (pure Python 3 stdlib + optional zero-dependency Node.js checker).

## Plug-and-Play Setup (Copy & Paste Into Any Coding Agent)

Paste this prompt into Cursor, Claude Code, Codex, Windsurf, Cline, or any coding agent with shell access inside your target project:

```text
Download (https://github.com/BJivi/CompartoHarness) into `.func-circuit/` inside this project (using `git clone [link of repo] .func-circuit`, or downloading and extracting its zip if git isn't available). Do not modify my application code yet.

1. Read `.func-circuit/README.md`, `.func-circuit/skill/SKILL.md`, and `.func-circuit/templates/AGENTS.snippet.md`.
2. Wire `.func-circuit/templates/AGENTS.snippet.md` into this project's existing agent instruction file (`AGENTS.md`, `CLAUDE.md`, `.cursor/rules/`, or `.github/copilot-instructions.md`) between `<!-- func-circuit:start -->` and `<!-- func-circuit:end -->` markers. Create `AGENTS.md` if none exists.
3. Detect Python 3 (`python3`, `python`, or `py -3`) and replace `<python-cmd>` in the snippet with it.
4. For every coding task from now on:
   - Plan nodes, ports, and expected CC (<= 4) before editing.
   - Keep functions flat (`max_nesting <= 1`), explicit (named intermediate variables), and pure in the core (I/O in edge adapters only).
   - Update `circuit.manifest.json` for changed/added circuit units.
   - Run:
    - Python: `<python-cmd> .func-circuit/verifier/cc_python.py --files <changed_py_files>`
    - JS/TS (if changed): `node .func-circuit/verifier/cc_js.mjs --files <changed_js_files>`
    - C++ (if changed): `<python-cmd> .func-circuit/verifier/cc_cpp.py --files <changed_cpp_files>`
    - Go (if changed): `<python-cmd> .func-circuit/verifier/cc_go.py --files <changed_go_files>`
    - Rust (if changed): `<python-cmd> .func-circuit/verifier/cc_rust.py --files <changed_rs_files>`
     - Manifest & live AST check: `<python-cmd> .func-circuit/verifier/check_circuit.py --manifest circuit.manifest.json --repo-root .`
     - Rebuild diagram: `<python-cmd> .func-circuit/visualizer/build_html.py --manifest circuit.manifest.json --out circuit-diagram.html`
   - Fix all violations before finishing and report Circuit Summary, Complexity Table, and Artifacts Updated.
```

## Quick Self-Check

```bash
bash scripts/verify_all.sh
```

## Repository Contents

- `skill/SKILL.md` — Rulebook and execution protocol for agents
- `schemas/circuit.schema.json` — JSON Schema (Draft 2020-12) for circuit manifests
- `verifier/cc_python.py` — Python AST verifier (`CC <= 4`, `nesting <= 1`, anti-compression checks)
- `verifier/cc_js.mjs` — Zero-dependency Node.js JS/TS verifier
- `verifier/cc_cpp.py`, `cc_go.py`, `cc_rust.py` — C++, Go, and Rust source checkers backed by the stdlib scanner in `cc_native.py`
- `verifier/check_circuit.py` — Manifest validator, file/symbol lookup, port-type check, 3-color DFS cycle detection, live metric reconciliation for Python/C++/Go/Rust
- `visualizer/build_html.py` — Deterministic offline single-file HTML circuit diagram generator
- `adapters/hooks/post_edit_check.sh` & `.ps1` — POSIX/WSL/Git Bash and Windows post-edit hooks
- `adapters/ci/circuit-gate.yml` — GitHub Actions CI gate
- `templates/AGENTS.snippet.md` — Drop-in snippet wired into target repos
- `templates/circuit.manifest.example.json` — Starter manifest template
- `scripts/verify_all.sh` & `scripts/install_into_project.sh` — Verification & installer scripts
- `tests/` — Fixtures and `unittest`/pytest-compatible test suite

## Language Coverage and Limits

The Python checker uses Python's AST. The JavaScript/TypeScript checker and the C++/Go/Rust scanners are dependency-free source analyzers. The C++/Go/Rust scanners are token-based—not compiler ASTs—so macros, unusual syntax, generated code, and language-specific constructs may be approximated. Treat the results as an automated gate, and add compiler/parser-backed checks for projects that need language-semantic guarantees. The circuit manifest and diagram format are language-neutral.
