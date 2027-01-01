#!/usr/bin/env python3
"""Shared standard-library token scanner for C++, Go, and Rust functions."""

import argparse
import json
import re
from pathlib import Path

MAX_CC = 4
MAX_NESTING = 1
TOKEN_RE = re.compile(r'''//[^\n]*|/\*[\s\S]*?\*/|"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`|[A-Za-z_][A-Za-z_0-9]*|&&|\|\||->|=>|::|\{|\}|\(|\)|\[|\]|;|\?|:|\.''')
CONTROL = {"if", "for", "while", "switch", "match", "catch", "try"}


def tokens_from(source):
    matches = TOKEN_RE.finditer(source)
    visible = (match for match in matches if not is_ignored(match.group(0)))
    return [(match.group(0), source.count("\n", 0, match.start()) + 1) for match in visible]


def is_ignored(value):
    return value.startswith(("//", "/*", '"', "'", "`"))


def matching(tokens, start, opening, closing):
    return matching_forward(tokens, start, opening, closing, 0)


def matching_forward(tokens, index, opening, closing, depth):
    if index >= len(tokens):
        return -1
    value = tokens[index][0]
    next_depth = depth + int(value == opening) - int(value == closing)
    if next_depth == 0:
        return index
    return matching_forward(tokens, index + 1, opening, closing, next_depth)


def function_ranges(tokens, language):
    if language == "go":
        return go_ranges(tokens)
    if language == "rust":
        return rust_ranges(tokens)
    return cpp_ranges(tokens)


def named_range(tokens, keyword, open_index, name):
    close_index = matching(tokens, open_index, "{", "}")
    if close_index < 0:
        return None
    return {"start": keyword, "open": open_index, "close": close_index, "name": name, "line": tokens[keyword][1]}


def go_ranges(tokens):
    return [found for index, (value, _) in enumerate(tokens) if value == "func" for found in [go_range(tokens, index)] if found]


def go_range(tokens, index):
    open_index = next_brace(tokens, index)
    if open_index < 0:
        return None
    name = go_name(tokens, index, open_index)
    return named_range(tokens, index, open_index, name)


def go_name(tokens, index, open_index):
    name_index = index + 1
    if tokens[name_index][0] == "(":
        receiver_end = matching(tokens, name_index, "(", ")")
        name_index = receiver_end + 1
    if name_index < open_index:
        return tokens[name_index][0]
    return "<unknown>"


def rust_ranges(tokens):
    return [found for index, (value, _) in enumerate(tokens) if value == "fn" for found in [rust_range(tokens, index)] if found]


def rust_range(tokens, index):
    name = tokens[index + 1][0] if index + 1 < len(tokens) else "<unknown>"
    open_index = next_brace(tokens, index)
    if open_index < 0:
        return None
    return named_range(tokens, index, open_index, name)


def cpp_ranges(tokens):
    return [cpp_range(tokens, index) for index, (value, _) in enumerate(tokens) if value == "{" and cpp_function_brace(tokens, index) and cpp_range(tokens, index)]


def cpp_function_brace(tokens, index):
    if index == 0 or tokens[index - 1][0] != ")":
        return False
    open_paren = matching_back(tokens, index - 1, "(", ")")
    if open_paren <= 0:
        return False
    return tokens[open_paren - 1][0] not in CONTROL


def cpp_range(tokens, open_index):
    close_index = matching(tokens, open_index, "{", "}")
    open_paren = matching_back(tokens, open_index - 1, "(", ")")
    name = tokens[open_paren - 1][0] if open_paren > 0 else "<unknown>"
    if close_index < 0:
        return None
    return {"start": open_paren, "open": open_index, "close": close_index, "name": name, "line": tokens[open_paren][1]}


def matching_back(tokens, start, opening, closing):
    return matching_backward(tokens, start, opening, closing, 0)


def matching_backward(tokens, index, opening, closing, depth):
    if index < 0:
        return -1
    value = tokens[index][0]
    next_depth = depth + int(value == closing) - int(value == opening)
    if next_depth == 0:
        return index
    return matching_backward(tokens, index - 1, opening, closing, next_depth)


def next_brace(tokens, start):
    candidates = [index for index in range(start, len(tokens)) if tokens[index][0] in {"{", ";"}]
    return candidates[0] if candidates and tokens[candidates[0]][0] == "{" else -1


def decisions(body, language):
    return 1 + keyword_decisions(body, language) + operator_decisions(body, language)


def keyword_decisions(body, language):
    controls = controls_for(language)
    keywords = sum(value in controls for value, _ in body)
    return keywords + branch_decisions(body, language)


def controls_for(language):
    return CONTROL - {"match"} if language == "rust" else CONTROL


def branch_decisions(body, language):
    if language == "rust":
        return rust_match_arms(body)
    return count_value(body, "case")


def operator_decisions(body, language):
    boolean_ops = sum(value in {"&&", "||"} for value, _ in body)
    ternaries = count_value(body, "?") if language == "cpp" else 0
    return boolean_ops + ternaries


def count_value(body, target):
    return sum(value == target for value, _ in body)


def rust_match_arms(body):
    match_indexes = [index for index, (value, _) in enumerate(body) if value == "match"]
    return sum(arms_after_match(body, index) for index in match_indexes)


def arms_after_match(body, match_index):
    opening = next_brace(body, match_index)
    if opening < 0:
        return 0
    closing = matching(body, opening, "{", "}")
    section = body[opening + 1:closing] if closing > opening else []
    return count_value(section, "=>")


def control_opens(body):
    return {brace for index, (value, _) in enumerate(body) if value in CONTROL for brace in [control_brace(body, index, value)] if brace >= 0}


def control_brace(body, start, keyword):
    allowance = 2 if keyword == "for" else 0
    return find_control_brace(body, start, allowance)


def next_control_boundary(body, start):
    candidates = [index for index in range(start, len(body)) if body[index][0] in {"{", ";", "}"}]
    return candidates[0] if candidates else -1


def find_control_brace(body, start, semicolons_left):
    boundary = next_control_boundary(body, start)
    if boundary < 0:
        return -1
    value = body[boundary][0]
    if value == "{":
        return boundary
    if control_scan_stops(value, semicolons_left):
        return -1
    return find_control_brace(body, boundary + 1, semicolons_left - 1)


def control_scan_stops(value, semicolons_left):
    return value == "}" or semicolons_left == 0


def nesting_depth(body):
    control_braces = control_opens(body)
    return nesting_walk(body, control_braces, 0, 0, 0)


def nesting_walk(body, control_braces, index, depth, maximum):
    if index >= len(body):
        return maximum
    value = body[index][0]
    current = depth + int(value == "{" and index in control_braces)
    current_max = max(maximum, current)
    next_depth = max(0, current - int(value == "}"))
    return nesting_walk(body, control_braces, index + 1, next_depth, current_max)


def expression_issues(body):
    values = [value for value, _ in body]
    issues = []
    if values.count("?") > 1:
        issues.append("chained ternary")
    return issues


def analyze_range(filename, body, item, language, max_cc, max_nesting):
    cc = decisions(body, language)
    nesting = nesting_depth(body)
    issues = expression_issues(body)
    if cc > max_cc:
        issues.append("CC exceeds limit")
    if nesting > max_nesting:
        issues.append("nesting exceeds limit")
    return {"file": str(filename), "function": item["name"], "line": item["line"], "cc": cc, "max_nesting": nesting, "violations": issues}


def function_body(tokens, item):
    inner = tokens[item["open"] + 1:item["close"]]
    return inner


def analyze_file(path, language, max_cc=MAX_CC, max_nesting=MAX_NESTING):
    source = Path(path).read_text(encoding="utf-8")
    tokens = tokens_from(source)
    ranges = function_ranges(tokens, language)
    reports = []
    for item in ranges:
        body = function_body(tokens, item)
        reports.append(analyze_range(path, body, item, language, max_cc, max_nesting))
    return reports


def parse_args(argv=None, language="cpp"):
    parser = argparse.ArgumentParser(description=f"Token-based {language} complexity verifier")
    parser.add_argument("--max-cc", type=int, default=MAX_CC)
    parser.add_argument("--max-nesting", type=int, default=MAX_NESTING)
    parser.add_argument("--json", action="store_true", dest="as_json")
    parser.add_argument("--files", nargs="+", required=True)
    return parser.parse_args(argv)


def file_failure(filename, error):
    return {"file": filename, "function": "<file>", "line": 0, "cc": 0, "max_nesting": 0, "violations": [str(error)]}


def collect_files(files, language, max_cc, max_nesting):
    return [report for filename in files for report in analyze_one(filename, language, max_cc, max_nesting)]


def analyze_one(filename, language, max_cc, max_nesting):
    try:
        return analyze_file(filename, language, max_cc, max_nesting)
    except OSError as error:
        return [file_failure(filename, error)]


def render(reports, as_json):
    if as_json:
        return json_output(reports)
    lines = [format_report(report) for report in reports]
    lines.append(summary_line(reports))
    return "\n".join(lines)


def json_output(reports):
    failed = any(report["violations"] for report in reports)
    return json.dumps({"ok": not failed, "functions": reports}, indent=2, sort_keys=True)


def summary_line(reports):
    failed = any(report["violations"] for report in reports)
    return f"Checked {len(reports)} function(s): {'FAIL' if failed else 'PASS'}"


def format_report(report):
    state = "FAIL" if report["violations"] else "PASS"
    extra = f" violations={'; '.join(report['violations'])}" if report["violations"] else ""
    return f"{state} {report['file']}:{report['line']} {report['function']} CC={report['cc']} nesting={report['max_nesting']}{extra}"


def main(argv=None, language="cpp"):
    args = parse_args(argv, language)
    reports = collect_files(args.files, language, args.max_cc, args.max_nesting)
    print(render(reports, args.as_json))
    return int(any(report["violations"] for report in reports))
