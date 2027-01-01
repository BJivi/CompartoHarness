#!/usr/bin/env node
import fs from 'node:fs';
import path from 'node:path';

const DEFAULT_CC = 4;
const DEFAULT_NESTING = 1;
const CONTROL = new Set(['if', 'for', 'while', 'switch', 'catch']);

function parseArgs(argv) {
  const options = { maxCc: DEFAULT_CC, maxNesting: DEFAULT_NESTING, json: false, files: [] };
  for (let index = 0; index < argv.length; index += 1) {
    const value = argv[index];
    index = applyOption(argv, options, value, index);
  }
  const fileIndex = argv.indexOf('--files');
  if (fileIndex >= 0) options.files = argv.slice(fileIndex + 1);
  return options;
}

function applyOption(argv, options, value, index) {
  if (value === '--max-cc') options.maxCc = Number(argv[index + 1]);
  if (value === '--max-nesting') options.maxNesting = Number(argv[index + 1]);
  if (value === '--json') options.json = true;
  return advancedIndex(value, index);
}

function advancedIndex(value, index) {
  if (value.startsWith('--max-')) return index + 1;
  return index;
}

function tokenize(source) {
  const withoutComments = source.replace(/\/\*[\s\S]*?\*\//g, ' ').replace(/\/\/[^\n]*/g, ' ');
  const withoutRegex = withoutComments.replace(/\/(?:\\.|[^/\\\n])+\/[gimsuy]*/g, ' ');
  const cleaned = withoutRegex.replace(/"(?:\\.|[^"\\])*"|'(?:\\.|[^'\\])*'|`(?:\\.|[^`\\])*`/g, ' ');
  const tokens = cleaned.match(/[A-Za-z_$][\w$]*|=>|&&|\|\||\?\.|\?|\{|\}|\(|\)|\.|;/g);
  return tokens || [];
}

function locateFunctions(tokens) {
  const starts = [];
  const found = [];
  for (let index = 0; index < tokens.length; index += 1) {
    if (isFunctionStart(tokens, index)) starts.push(index);
    if (tokens[index] === '=>') found.push(arrowRange(tokens, index));
  }
  const declarations = starts.map((start) => locateBody(tokens, start));
  return declarations.concat(found).filter(Boolean);
}

function isFunctionStart(tokens, index) {
  return isDeclaration(tokens, index) || isBlockArrow(tokens, index);
}

function isDeclaration(tokens, index) {
  return tokens[index] === 'function' && declaration_follows(tokens, index);
}

function isBlockArrow(tokens, index) {
  return tokens[index] === '=>' && tokens[index + 1] === '{';
}

function arrowRange(tokens, index) {
  if (tokens[index + 1] === '{') return null;
  const end = expressionEnd(tokens, index + 1);
  return { start: index, open: index - 1, close: end + 1, name: tokens[index - 1] || '<anonymous>', arrow: true };
}

function expressionEnd(tokens, start) {
  let round = 0;
  let square = 0;
  let braces = 0;
  for (let index = start; index < tokens.length; index += 1) {
    const token = tokens[index];
    if (isExpressionBoundary(token, round, square, braces)) return index - 1;
    [round, square, braces] = updateDelimiterDepth(token, round, square, braces);
  }
  return tokens.length - 1;
}

function isExpressionBoundary(token, round, square, braces) {
  const top = round === 0 && square === 0 && braces === 0;
  return top && [',', ';', ')', '}', ']'].includes(token);
}

function updateDelimiterDepth(token, round, square, braces) {
  round = adjustDepth(round, token, '(', ')');
  square = adjustDepth(square, token, '[', ']');
  braces = adjustDepth(braces, token, '{', '}');
  return [round, square, braces];
}

function adjustDepth(depth, token, opening, closing) {
  if (token === opening) return depth + 1;
  if (token === closing) return Math.max(0, depth - 1);
  return depth;
}

function declaration_follows(tokens, index) {
  const next = tokens[index + 1];
  return next === '(' || /^[A-Za-z_$]/.test(next || '');
}

function locateBody(tokens, start) {
  const open = tokens.indexOf('{', start);
  if (open < 0) return null;
  const close = matchingClose(tokens, open);
  if (close < 0) return null;
  const name = functionName(tokens, start);
  return { start, open, close, name, arrow: tokens[start] === '=>' };
}

function functionName(tokens, start) {
  if (tokens[start] === 'function') return tokens[start + 1];
  return tokens[start - 1] || '<anonymous>';
}

function matchingClose(tokens, open) {
  let depth = 0;
  for (let index = open; index < tokens.length; index += 1) {
    depth += Number(tokens[index] === '{') - Number(tokens[index] === '}');
    if (depth === 0) return index;
  }
  return -1;
}

function nestedRanges(ranges, range) {
  return ranges.filter((item) => item.start > range.start && item.start < range.close);
}

function functionTokens(tokens, ranges, range) {
  const nested = nestedRanges(ranges, range);
  const excluded = new Set();
  for (const item of nested) {
    for (let index = item.start; index <= item.close; index += 1) excluded.add(index);
  }
  return tokens.slice(range.open + 1, range.close).filter((_, index) => !excluded.has(range.open + 1 + index));
}

function decisionScore(tokens) {
  const keywords = tokens.filter((token) => ['if', 'for', 'while', 'case', 'catch'].includes(token)).length;
  const operators = tokens.filter((token) => ['&&', '||', '?'].includes(token)).length;
  return 1 + keywords + operators;
}

function blockNesting(tokens) {
  let depth = 0;
  let maximum = 0;
  for (let index = 0; index < tokens.length; index += 1) {
    const token = tokens[index];
    if (startsControlBlock(tokens, index)) depth += 1;
    maximum = Math.max(maximum, depth);
    depth = closeControlBlock(token, depth);
  }
  return maximum;
}

function startsControlBlock(tokens, index) {
  const control = CONTROL.has(tokens[index]);
  return control && tokens.slice(index + 1, index + 5).includes('{');
}

function closeControlBlock(token, depth) {
  if (token === '}' && depth > 0) return depth - 1;
  return depth;
}

function compressionErrors(tokens, isArrow) {
  return [pipelineError(tokens), ternaryError(tokens), denseArrowError(tokens, isArrow)].filter(Boolean);
}

function pipelineError(tokens) {
  const joined = tokens.join(' ');
  return /\. map .* \. filter .* \. reduce /.test(joined) ? 'compressed map/filter/reduce pipeline' : null;
}

function ternaryError(tokens) {
  const count = tokens.filter((token) => token === '?').length;
  return count > 1 ? 'chained ternary' : null;
}

function denseArrowError(tokens, isArrow) {
  const operatorCount = tokens.filter((token) => ['?', '&&', '||'].includes(token)).length;
  return isArrow && operatorCount > 3 ? 'dense arrow function' : null;
}

function analyzeRange(filename, tokens, ranges, range, options) {
  const body = functionTokens(tokens, ranges, range);
  const cc = decisionScore(body);
  const nesting = blockNesting(body);
  const violations = compressionErrors(body, range.arrow === true);
  if (cc > options.maxCc) violations.push('CC exceeds limit');
  if (nesting > options.maxNesting) violations.push('nesting exceeds limit');
  return { file: filename, function: range.name, cc, max_nesting: nesting, violations };
}

function analyzeFile(filename, options) {
  const source = fs.readFileSync(filename, 'utf8');
  const tokens = tokenize(source);
  const ranges = locateFunctions(tokens);
  return ranges.map((range) => analyzeRange(filename, tokens, ranges, range, options));
}

function formatReport(report) {
  const state = report.violations.length ? 'FAIL' : 'PASS';
  return `${state} ${report.file} ${report.function} CC=${report.cc} nesting=${report.max_nesting}`;
}

function collectReports(options) {
  const reports = [];
  for (const filename of options.files) {
    try {
      reports.push(...analyzeFile(filename, options));
    } catch (error) {
      reports.push({ file: path.resolve(filename), function: '<file>', cc: 0, max_nesting: 0, violations: [String(error)] });
    }
  }
  return reports;
}

function writeReports(options, reports, failed) {
  if (options.json) {
    process.stdout.write(`${JSON.stringify({ ok: !failed, functions: reports }, null, 2)}\n`);
    return;
  }
  for (const report of reports) process.stdout.write(`${formatReport(report)}\n`);
}

function main() {
  const options = parseArgs(process.argv.slice(2));
  const reports = collectReports(options);
  const failed = reports.some((report) => report.violations.length > 0);
  writeReports(options, reports, failed);
  process.exitCode = failed ? 1 : 0;
}

main();
