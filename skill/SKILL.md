---
name: function-circuit-compartmentalization
description: Enforce strict cyclomatic complexity (CC <= 4), flat stepwise algorithms (no deep nesting or clever compression), standalone function/API contracts, circuit-style composition, and a standalone HTML function-circuit diagram.
---

# Function-Level Compartmentalization Skill

Treat every program as a **circuit of small, flat, stepwise functions** wired together through explicit inputs and outputs.

## Hard Rules (Non-Negotiable)

1. **Strict Cyclomatic Complexity Cap (`CC <= 4`, target `1–3`)**
   - Compute cyclomatic complexity for every function: `CC = 1 + decision points` (`if`, `elif`, `for`, `while`, `case`, `catch`, `&&`, `||`, ternary `? :`).
   - **Never exceed `4`** in any single function. If a function reaches `5+`, decompose it into separate named steps before finishing.
   - Orchestrator/entrypoint functions should ideally be `CC = 1` (pure straight-line wiring).

2. **Stepwise Algorithms — Flat, Readable, Explicit**
   - Write every function as a **linear sequence of clear, named steps** (top to bottom: validate -> transform -> return).
   - **Max nesting depth: `1`** (at most a single `if` or `for` inside a function—never a loop inside a branch, branch inside a loop, or nested `if/else` chains). Use guard clauses / early returns instead of `else` blocks.
   - **No excessive shortening or clever one-liners**:
     - Do not cram multiple operations into nested comprehensions, chained ternaries, dense lambdas, regex magic, or unreadable `.map().filter().reduce()` pipelines.
     - Assign intermediate values to descriptive variable names so each step is inspectable in a debugger and easy to map onto the circuit diagram.
     - Split multi-stage logic into distinct functions rather than shortening it to stay under the CC cap.

3. **Standalone Function / API Contracts**
   - Every feature is a standalone function or explicit API boundary with:
     - Explicit, typed/validated **inputs** (`InputContract`)
     - Explicit, typed/validated **outputs** (`OutputContract`)
     - Explicit **side-effect / error declarations** (no hidden global mutation, no silent env reads inside core nodes)
   - Isolate I/O (network, disk, DB, clock, RNG) in edge adapter functions; keep interior circuit nodes pure and deterministic.

4. **Circuit Topology ("Wiring Diagram" Rules)**
   - Maintain a `circuit.manifest.json` listing:
     - **Nodes**: `id`, `name`, `role` (`source` | `gate` | `sink` | `adapter`), `file`, `symbol`, `cc`, `max_nesting`, `inputs`, `outputs`
     - **Edges (Wires)**: `from_node`, `from_port`, `to_node`, `to_port`, `data_type`
   - No cyclic data dependencies unless explicitly declared as a feedback/latch node with a termination guard.
   - Entrypoints only wire nodes in sequence—no business logic inside them.

5. **Mandatory Standalone HTML Circuit Visualizer**
   - Generate/update a **single self-contained HTML file** (`circuit-diagram.html`) with **zero external dependencies** (inline SVG + CSS + JS only).
   - Render:
     - Nodes as circuit blocks showing **name, CC badge (color-coded against cap `4`), nesting badge, and I/O ports**
     - Directed wires connecting matching ports (click/hover to highlight upstream and downstream signal paths)
     - Summary bar: **max CC, avg CC, max nesting, total nodes, total wires, rule violations**
     - Embedded/toggleable **JSON manifest** so the diagram stays diffable and auditable.

## Language Checker Selection

- Python: `verifier/cc_python.py` (AST-backed).
- JavaScript / TypeScript: `verifier/cc_js.mjs` (Node.js built-ins only).
- C++: `verifier/cc_cpp.py`; Go: `verifier/cc_go.py`; Rust: `verifier/cc_rust.py` (shared dependency-free token scanner).
- The C++, Go, and Rust scanners are structural heuristics, not compiler parsers. Review unusual syntax/macros/generated code and use compiler-backed tooling when exact semantic coverage is required.

## Execution Protocol (Every Task)

1. **Plan the Circuit First**: List the nodes, step order, ports, and expected CC (`<= 4`) before writing code.
2. **Implement Stepwise Units**: Write flat, explicit functions (`CC <= 4`, `nesting <= 1`) with intermediate named variables.
3. **Audit**: Produce a per-function table verifying `CC`, `Nesting`, and `Stepwise Check`. Flag any `CC > 4`, `nesting > 1`, or compressed one-liner as a blocker and refactor immediately.
4. **Emit Circuit Artifacts**: Output `circuit.manifest.json` and the offline `circuit-diagram.html`.
5. **Verify**: Confirm all wired port types match and the HTML opens cleanly offline.

## Required Agent Output Format

- **Circuit Summary**: Node count, wire count, max CC, max nesting, pass/fail.
- **Complexity & Style Table**: `Function | File | CC (<=4) | Nesting (<=1) | Stepwise (Y/N) | Inputs -> Outputs`
- **Artifacts Created/Updated**: Source files, `circuit.manifest.json`, `circuit-diagram.html`.
