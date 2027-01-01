#!/usr/bin/env python3
"""Stdlib AST checks for complexity, nesting, and compressed expressions."""

import argparse
import ast
import json
from itertools import chain
from pathlib import Path

MAX_CC = 4
MAX_NESTING = 1
CONTROL_TYPES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.Try, ast.With, ast.AsyncWith)
DECISION_TYPES = (ast.If, ast.For, ast.AsyncFor, ast.While, ast.IfExp, ast.ExceptHandler, ast.comprehension)


def descendants(root):
    function_types = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
    children = list(ast.iter_child_nodes(root))
    paths = (chain((item,), descendants(item)) if not isinstance(item, function_types) else (item,) for item in children)
    return chain.from_iterable(paths)


def decisions(node):
    base = sum(isinstance(item, DECISION_TYPES) for item in descendants(node))
    boolean = sum(len(item.values) - 1 for item in descendants(node) if isinstance(item, ast.BoolOp))
    cases = sum(isinstance(item, ast.match_case) for item in descendants(node))
    return base + boolean + cases


def nested_depth(item, depth):
    function_types = (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)
    current = depth + int(isinstance(item, CONTROL_TYPES))
    children = [nested_depth(child, current) for child in ast.iter_child_nodes(item) if not isinstance(child, function_types)]
    return max(children, default=current)


def nesting(node):
    body_depths = [nested_depth(item, 0) for item in node.body]
    return max(body_depths, default=0)


def chained_call_depth(call):
    current = call.func
    depth = 1
    while isinstance(current, (ast.Attribute, ast.Call)):
        depth += 1
        current = current.value if isinstance(current, ast.Attribute) else current.func
    return depth


def compressed_expressions(node):
    items = list(descendants(node))
    checks = compression_checks(items)
    return [message for active, message in checks if active]


def compression_checks(items):
    return (nested_comp_check(items), ternary_check(items), lambda_check(items), deep_call_check(items))


def nested_comp_check(items):
    comp_types = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    parents = ancestor_map(items)
    invalid = any(isinstance(item, comp_types) and comp_ancestor(item, parents) for item in items)
    return invalid, "nested comprehension"


def ancestor_map(items):
    parents = {}
    for parent in items:
        add_parent_children(parent, parents)
    return parents


def add_parent_children(parent, parents):
    for child in ast.iter_child_nodes(parent):
        parents[child] = parent


def comp_ancestor(item, parents):
    parent = parents.get(item)
    comp_types = (ast.ListComp, ast.SetComp, ast.DictComp, ast.GeneratorExp)
    if parent is None:
        return False
    if isinstance(parent, comp_types):
        return True
    return comp_ancestor(parent, parents)


def ternary_check(items):
    invalid = any(isinstance(item, ast.IfExp) and isinstance(item.orelse, ast.IfExp) for item in items)
    return invalid, "chained ternary"


def lambda_check(items):
    invalid = any(isinstance(item, ast.Lambda) and lambda_is_dense(item) for item in items)
    return invalid, "dense lambda"


def deep_call_check(items):
    depth = max((chained_call_depth(item) for item in items if isinstance(item, ast.Call)), default=0)
    return depth > 5, "deep call chain"


def lambda_is_dense(item):
    operation_types = (ast.Call, ast.BinOp, ast.BoolOp, ast.IfExp)
    operation_count = sum(isinstance(part, operation_types) for part in ast.walk(item.body))
    return operation_count > 4


def function_report(node, filename, max_cc, max_nesting):
    cc = 1 + decisions(node)
    depth = nesting(node)
    checks = ((cc > max_cc, "CC exceeds limit"), (depth > max_nesting, "nesting exceeds limit"))
    violations = compressed_expressions(node) + [message for active, message in checks if active]
    return {"file": str(filename), "function": node.name, "line": node.lineno, "cc": cc, "max_nesting": depth, "violations": sorted(set(violations))}


def analyze_file(path, max_cc, max_nesting):
    source = Path(path).read_text(encoding="utf-8")
    tree = ast.parse(source, filename=str(path))
    functions = [item for item in ast.walk(tree) if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef))]
    reports = [function_report(item, path, max_cc, max_nesting) for item in functions]
    return sorted(reports, key=lambda report: (report["file"], report["line"], report["function"]))


def load_reports(filename, max_cc, max_nesting):
    try:
        return analyze_file(filename, max_cc, max_nesting)
    except (OSError, SyntaxError) as error:
        return syntax_report(filename, error)


def syntax_report(filename, error):
    return [{"file": filename, "function": "<file>", "line": 0, "cc": 0, "max_nesting": 0, "violations": [str(error)]}]


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--max-cc", type=int, default=MAX_CC)
    parser.add_argument("--max-nesting", type=int, default=MAX_NESTING)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--files", nargs="+", required=True)
    return parser.parse_args(argv)


def format_report(report):
    status = "FAIL" if report["violations"] else "PASS"
    details = f" violations={'; '.join(report['violations'])}" if report["violations"] else ""
    return f"{status} {report['file']}:{report['line']} {report['function']} CC={report['cc']} nesting={report['max_nesting']}{details}"


def main(argv=None):
    args = parse_args(argv)
    reports = list(chain.from_iterable(load_reports(name, args.max_cc, args.max_nesting) for name in args.files))
    failed = any(report["violations"] for report in reports)
    print(render_output(args.as_json, reports, failed))
    return int(failed)


def render_output(as_json, reports, failed):
    if as_json:
        return json.dumps({"ok": not failed, "functions": reports}, sort_keys=True, indent=2)
    lines = [format_report(report) for report in reports]
    lines.append(f"Checked {len(reports)} function(s): {'FAIL' if failed else 'PASS'}")
    return "\n".join(lines)


if __name__ == "__main__":
    raise SystemExit(main())
