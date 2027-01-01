<!-- func-circuit:start -->
## Function Circuit Rules (Enforced)

- Before edits, name the circuit nodes, input/output ports, step order, and expected cyclomatic complexity. Keep every function at `CC <= 4` and `max_nesting <= 1`; use guard clauses and named intermediate values.
- Keep core nodes pure and deterministic. Put filesystem, network, database, clock, and RNG work in explicit edge adapters. Declare input/output types and side effects/errors at API boundaries.
- Update `circuit.manifest.json` for each changed circuit unit. Wires must match port data types; cycles require a guarded feedback latch and termination condition.
- After edits run the matching checker: Python `cc_python.py`, JS/TS `cc_js.mjs`, C++ `cc_cpp.py`, Go `cc_go.py`, Rust `cc_rust.py`. Each uses `--files <changed_files>`; use `<python-cmd>` for Python scripts and `node` for JS/TS.
- Then run `<python-cmd> .func-circuit/verifier/check_circuit.py --manifest circuit.manifest.json --repo-root .` and regenerate with `<python-cmd> .func-circuit/visualizer/build_html.py --manifest circuit.manifest.json --out circuit-diagram.html`.
- Treat every checker failure as a blocker. Finish with Circuit Summary, Complexity & Style Table, and Artifacts Updated.
<!-- func-circuit:end -->
