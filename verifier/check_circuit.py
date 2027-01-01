#!/usr/bin/env python3
"""Validate circuit manifests, topology, ports, symbols, and live Python metrics."""

import argparse
import ast
import json
from itertools import chain
from pathlib import Path

try:
    from verifier.cc_python import analyze_file
    from verifier.cc_native import analyze_file as analyze_native_file
except ImportError:
    from cc_python import analyze_file
    from cc_native import analyze_file as analyze_native_file

NODE_REQUIRED = ("id", "name", "role", "file", "symbol", "cc", "max_nesting", "inputs", "outputs")
PORT_REQUIRED = ("name", "data_type")
EDGE_REQUIRED = ("from_node", "from_port", "to_node", "to_port", "data_type")
ROLES = {"source", "gate", "sink", "adapter"}


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def required_errors(value, fields, label):
    return [f"{label} missing {key}" for key in fields if key not in value]


def unknown_errors(value, fields, label):
    return [f"{label} has unknown field: {key}" for key in value if key not in fields]


def check_top_level(data):
    if not isinstance(data, dict):
        return ["manifest must be an object"]
    errors = required_errors(data, ("version", "name", "limits", "nodes", "edges"), "manifest")
    errors.extend(unknown_errors(data, {"version", "name", "limits", "nodes", "edges"}, "manifest"))
    checks = ((not positive_int(data.get("version")), "version must be a positive integer"), (not nonempty_text(data.get("name")), "name must be a non-empty string"), (not isinstance(data.get("limits"), dict), "limits must be an object"), (not isinstance(data.get("nodes"), list), "nodes must be an array"), (not isinstance(data.get("edges"), list), "edges must be an array"))
    errors.extend(message for active, message in checks if active)
    return errors


def positive_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value > 0


def nonnegative_int(value):
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def nonempty_text(value):
    return isinstance(value, str) and bool(value)


def check_limits(limits):
    errors = required_errors(limits, ("max_cc", "max_nesting"), "limits")
    errors.extend(unknown_errors(limits, {"max_cc", "max_nesting"}, "limits"))
    checks = ((not positive_int(limits.get("max_cc")), "limits.max_cc must be a positive integer"), (not nonnegative_int(limits.get("max_nesting")), "limits.max_nesting must be a non-negative integer"))
    errors.extend(message for active, message in checks if active)
    return errors


def check_port(port, where):
    errors = required_errors(port, PORT_REQUIRED, where)
    errors.extend(unknown_errors(port, {"name", "data_type", "required", "description"}, where))
    checks = ((not nonempty_text(port.get("name")), f"{where}.name must be a non-empty string"), (not nonempty_text(port.get("data_type")), f"{where}.data_type must be a non-empty string"))
    errors.extend(message for active, message in checks if active)
    return errors


def check_node(node):
    label = f"node {node.get('id', '?')}"
    errors = required_errors(node, NODE_REQUIRED, label)
    allowed = set(NODE_REQUIRED) | {"feedback_latch"}
    errors.extend(unknown_errors(node, allowed, label))
    errors.extend(node_text_errors(node, label))
    checks = ((node.get("role") not in ROLES, f"{label} has invalid role"), (not positive_int(node.get("cc")), f"{label} cc must be a positive integer"), (not nonnegative_int(node.get("max_nesting")), f"{label} max_nesting must be a non-negative integer"), (not isinstance(node.get("inputs"), list), f"{label} inputs must be an array"), (not isinstance(node.get("outputs"), list), f"{label} outputs must be an array"))
    errors.extend(message for active, message in checks if active)
    errors.extend(port_array_errors(node, "inputs"))
    errors.extend(port_array_errors(node, "outputs"))
    errors.extend(latch_errors(node))
    return errors


def node_text_errors(node, label):
    fields = ("id", "name", "file", "symbol")
    return [f"{label}.{field} must be a non-empty string" for field in fields if not nonempty_text(node.get(field))]


def port_array_errors(node, direction):
    ports = node.get(direction, [])
    valid_ports = dictionary_ports(ports)
    invalid_items = invalid_port_items(node, direction, ports, valid_ports)
    port_errors = list(chain.from_iterable(map(lambda pair: check_port(pair[1], f"{node.get('id', '?')} {direction}[{pair[0]}]"), enumerate(valid_ports))))
    return invalid_items + port_errors


def dictionary_ports(ports):
    if not isinstance(ports, list):
        return []
    return [port for port in ports if isinstance(port, dict)]


def invalid_port_items(node, direction, ports, valid_ports):
    if not isinstance(ports, list):
        return []
    if len(valid_ports) == len(ports):
        return []
    return [f"{node.get('id', '?')} {direction} entries must be objects"]


def latch_errors(node):
    latch = node.get("feedback_latch")
    if not isinstance(latch, dict):
        return invalid_latch_type(node)
    unknown = unknown_errors(latch, {"guarded", "termination_condition"}, f"node {node.get('id', '?')} feedback_latch")
    invalid = latch_guard_errors(node, latch)
    return unknown + invalid


def invalid_latch_type(node):
    if "feedback_latch" not in node:
        return []
    return [f"node {node.get('id', '?')} feedback_latch must be an object"]


def latch_guard_errors(node, latch):
    guarded = latch.get("guarded") is True
    terminated = nonempty_text(latch.get("termination_condition"))
    if guarded and terminated:
        return []
    return [f"node {node.get('id', '?')} feedback latch must be guarded with a termination condition"]


def check_edge(edge):
    label = f"edge {edge.get('from_node', '?')}->{edge.get('to_node', '?')}"
    errors = required_errors(edge, EDGE_REQUIRED, label)
    errors.extend(unknown_errors(edge, set(EDGE_REQUIRED), label))
    errors.extend([f"{label}.{field} must be a non-empty string" for field in EDGE_REQUIRED if not nonempty_text(edge.get(field))])
    return errors


def valid_dicts(items):
    return [item for item in items if isinstance(item, dict)]


def duplicate_ids(nodes):
    ids = [node.get("id") for node in nodes]
    return [f"duplicate node id: {node_id}" for node_id in set(ids) if ids.count(node_id) > 1]


def validate_manifest(data):
    errors = check_top_level(data)
    if not isinstance(data, dict):
        return errors
    errors.extend(container_errors(data))
    errors.extend(node_edge_errors(data))
    errors.extend(metric_limit_errors(data))
    return errors


def container_errors(data):
    limits = data.get("limits", {})
    return check_limits(limits) if isinstance(limits, dict) else []


def node_edge_errors(data):
    nodes = valid_dicts(data.get("nodes", [])) if isinstance(data.get("nodes"), list) else []
    edges = valid_dicts(data.get("edges", [])) if isinstance(data.get("edges"), list) else []
    errors = list(chain.from_iterable(map(check_node, nodes)))
    errors.extend(list(chain.from_iterable(map(check_edge, edges))))
    errors.extend(duplicate_ids(nodes))
    return errors


def metric_limit_errors(data):
    limits = data.get("limits", {})
    max_cc = limits.get("max_cc", 4)
    max_nesting = limits.get("max_nesting", 1)
    if not valid_metric_limits(max_cc, max_nesting):
        return []
    nodes = valid_dicts(data.get("nodes", []))
    return list(chain.from_iterable(map(lambda node: node_metric_limit_errors(node, max_cc, max_nesting), nodes)))


def valid_metric_limits(max_cc, max_nesting):
    return positive_int(max_cc) and nonnegative_int(max_nesting)


def node_metric_limit_errors(node, max_cc, max_nesting):
    return cc_limit_error(node, max_cc) + nesting_limit_error(node, max_nesting)


def cc_limit_error(node, max_cc):
    exceeds = positive_int(node.get("cc")) and node["cc"] > max_cc
    return [f"node {node.get('id')} CC exceeds manifest limit"] if exceeds else []


def nesting_limit_error(node, max_nesting):
    exceeds = nonnegative_int(node.get("max_nesting")) and node["max_nesting"] > max_nesting
    return [f"node {node.get('id')} nesting exceeds manifest limit"] if exceeds else []


def port_type(node, direction, port_name):
    ports = node.get(direction, [])
    matches = [port.get("data_type") for port in ports if isinstance(port, dict) and port.get("name") == port_name]
    return matches[0] if len(matches) == 1 else None


def wire_errors(edge, nodes):
    source = nodes.get(edge.get("from_node"), {})
    target = nodes.get(edge.get("to_node"), {})
    source_type = port_type(source, "outputs", edge.get("from_port"))
    target_type = port_type(target, "inputs", edge.get("to_port"))
    return absent_node_errors(edge, source, target) + absent_port_errors(edge, source_type, target_type) + type_mismatch_errors(edge, source_type, target_type)


def absent_node_errors(edge, source, target):
    return [f"wire references missing node: {edge}"] if not source or not target else []


def absent_port_errors(edge, source_type, target_type):
    missing = source_type is None or target_type is None
    return [f"wire references missing port: {edge}"] if missing else []


def type_mismatch_errors(edge, source_type, target_type):
    mismatch = port_types_differ(source_type, target_type)
    mismatch = mismatch or edge.get("data_type") != source_type
    return [f"wire type mismatch: {edge}"] if mismatch else []


def port_types_differ(source_type, target_type):
    both_exist = source_type is not None and target_type is not None
    return both_exist and source_type != target_type


def check_wires(data):
    nodes = {node["id"]: node for node in valid_dicts(data.get("nodes", [])) if "id" in node}
    edges = valid_dicts(data.get("edges", []))
    return list(chain.from_iterable(map(lambda edge: wire_errors(edge, nodes), edges)))


def visit_cycle(node_id, adjacency, colors):
    color = colors.get(node_id, 0)
    if color == 2:
        return False
    if color == 1:
        return True
    colors[node_id] = 1
    cycle_found = any(visit_cycle(target, adjacency, colors) for target in adjacency.get(node_id, []))
    colors[node_id] = 2
    return cycle_found


def cycle_allowed(data):
    nodes = valid_dicts(data.get("nodes", []))
    latches = [node.get("feedback_latch", {}) for node in nodes]
    return any(latch.get("guarded") is True and nonempty_text(latch.get("termination_condition")) for latch in latches if isinstance(latch, dict))


def check_cycles(data):
    adjacency = circuit_adjacency(data)
    cycle = any(visit_cycle(node_id, adjacency, {}) for node_id in adjacency)
    return cycle_errors(cycle, data)


def circuit_adjacency(data):
    nodes = valid_dicts(data.get("nodes", []))
    adjacency = {node["id"]: [] for node in nodes if "id" in node}
    edges = valid_dicts(data.get("edges", []))
    for edge in edges:
        adjacency.setdefault(edge.get("from_node"), []).append(edge.get("to_node"))
    return adjacency


def cycle_errors(cycle, data):
    return ["unguarded cycle detected"] if cycle and not cycle_allowed(data) else []


def symbol_exists(path, symbol):
    language = native_language(path)
    if language:
        reports = analyze_native_file(path, language, 10**6, 10**6)
        return any(item["function"] == symbol for item in reports)
    tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
    types = (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)
    names = {node.name for node in ast.walk(tree) if isinstance(node, types)}
    return symbol in names


def existing_symbol_errors(path, node):
    exists = symbol_exists(path, node.get("symbol", ""))
    return [] if exists else [f"symbol not found: {node.get('symbol')} in {path}"]


def metric_mismatch_errors(node, report):
    checks = ((node.get("cc") != report["cc"], f"reported CC mismatch for {node.get('id')}: manifest={node.get('cc')} live={report['cc']}"), (node.get("max_nesting") != report["max_nesting"], f"reported nesting mismatch for {node.get('id')}: manifest={node.get('max_nesting')} live={report['max_nesting']}"))
    return [message for mismatch, message in checks if mismatch]


def live_metric_errors(path, node):
    reports = live_reports(path)
    report = next((item for item in reports if item["function"] == node.get("symbol")), None)
    missing = [f"function missing from AST metrics: {node.get('symbol')}"] if report is None else []
    return missing + (metric_mismatch_errors(node, report) if report else [])


def native_language(path):
    suffixes = {".cpp": "cpp", ".cc": "cpp", ".cxx": "cpp", ".h": "cpp", ".hpp": "cpp", ".hh": "cpp", ".hxx": "cpp", ".go": "go", ".rs": "rust"}
    return suffixes.get(path.suffix.lower())


def live_reports(path):
    language = native_language(path)
    if language:
        return analyze_native_file(path, language, 10**6, 10**6)
    return analyze_file(path, 10**6, 10**6)


def live_node_errors(node, root):
    path = root / node.get("file", "")
    if not path.is_file():
        return [f"missing source file: {path}"]
    errors = existing_symbol_errors(path, node)
    supported = path.suffix == ".py" or native_language(path) is not None
    return errors + (live_metric_errors(path, node) if supported else [])


def check_live(data, repo_root):
    root = Path(repo_root)
    nodes = valid_dicts(data.get("nodes", []))
    return list(chain.from_iterable(map(lambda node: live_node_errors(node, root), nodes)))


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True)
    parser.add_argument("--repo-root")
    return parser.parse_args(argv)


def load_errors(manifest):
    try:
        return load_json(manifest), []
    except (OSError, json.JSONDecodeError) as error:
        return None, [f"cannot load manifest: {error}"]


def check_data(data, repo_root):
    errors = validate_manifest(data)
    if not isinstance(data, dict):
        return errors
    errors.extend(check_wires(data))
    errors.extend(check_cycles(data))
    errors.extend(check_live(data, repo_root) if repo_root else [])
    return errors


def report_errors(errors):
    for error in errors:
        print(f"ERROR: {error}")


def main(argv=None):
    args = parse_args(argv)
    data, load_failures = load_errors(args.manifest)
    errors = load_failures + (check_data(data, args.repo_root) if data is not None else [])
    report_errors(errors)
    print(summary_line(errors, data))
    return int(bool(errors))


def summary_line(errors, data):
    nodes = data.get("nodes", []) if isinstance(data, dict) else []
    edges = data.get("edges", []) if isinstance(data, dict) else []
    status = "FAIL" if errors else "PASS"
    return f"Circuit check: {status} ({len(nodes)} nodes, {len(edges)} wires)"


if __name__ == "__main__":
    raise SystemExit(main())
