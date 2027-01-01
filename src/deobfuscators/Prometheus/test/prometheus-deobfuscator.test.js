'use strict';

const test = require('node:test');
const assert = require('node:assert/strict');
const { Context, ast, deobfuscate, parse, validateOutput } = require('../src');
const format = require('../src/steps/09-fmt');

test('Prometheus-style local names use API results and compact payload labels', () => {
  const source = [
    'local a = game:GetService("Players")',
    'local b = a:GetPlayers()',
    'local c = game:HttpGet("https://raw.githubusercontent.com/example/repo/main/script.lua")',
    'local d = {"SkinColor", "tan"}',
    'print(a); print(a); print(b); print(b); print(c); print(c); print(d); print(d)',
  ].join('\n');

  const result = deobfuscate(source, { detect: false });
  assert.match(result.code, /local players = game:GetService\("Players"\)/);
  assert.match(result.code, /local playerList = players:GetPlayers\(\)/);
  assert.match(result.code, /local httpResponse = game:HttpGet\(/);
  assert.match(result.code, /local skinColor = \{ "SkinColor", "tan" \}/);
  assert.doesNotMatch(result.code, /httpsRawGithubusercontentCom/i);
  assert.equal(result.validation.valid, true);
  assert.equal(result.validation.transformedOutputValid, true);
  parse(result.code);
});

test('formatter removes empty local declarations before printing', () => {
  const chunk = ast.chunk(ast.block([{
    kind: ast.Kind.LocalDeclaration,
    names: [],
    expressions: [],
    bindings: [],
  }]));
  const context = new Context(chunk);
  format.run(context);
  const code = context.source();

  assert.doesNotMatch(code, /^\s*local\s*$/m);
  assert.doesNotThrow(() => parse(code));
});

test('jump cleanup handles leaving statements and bounded return tails', () => {
  const jumps = require('../src/beautify/jumps');
  const source = [
    'while true do',
    '  break',
    '  goto dead',
    '  ::dead::',
    'end',
    'goto finish',
    '::finish::',
    'do return 7 end',
  ].join('\n');
  const context = new Context(parse(source));
  context.resolve();

  assert.doesNotThrow(() => jumps.clean(context.chunk));
  context.resolve();
  const output = context.source();
  assert.doesNotThrow(() => parse(output));
  assert.doesNotMatch(output, /goto\s/);
});

test('invalid transformed output rolls back to the already parsed original', () => {
  const original = 'print("safe original")\n';
  const context = new Context(parse(original));
  context.source = () => 'local = 1\n';

  const result = validateOutput(context, original, 'fixture.lua');
  assert.equal(result.validation.valid, true);
  assert.equal(result.validation.transformedOutputValid, false);
  assert.equal(result.validation.fallback, true);
  assert.equal(result.code, original);
  assert.equal(context.stats['validation.fallback'], 1);
  assert.ok(context.warnings.some((warning) => /original input returned unchanged/.test(warning.message)));
  assert.doesNotThrow(() => parse(result.code));
});

test('deobfuscate output is reparsed before it is returned', () => {
  const result = deobfuscate('local answer = 40 + 2\nprint(answer)\n', { detect: false });
  assert.equal(result.validation.valid, true);
  assert.equal(result.validation.transformedOutputValid, true);
  assert.equal(result.validation.fallback, false);
  parse(result.code);
});

test('large Prometheus sources drop unused folded locals before interpretation', () => {
  const deadLocals = Array.from({ length: 32000 }, (_, index) =>
    `local q${String(index).padStart(5, '0')}=(1+2)`).join(' ');
  const source = `return(function(...)local t={"\\065";"\\066"} ${deadLocals} return t[1]end)(...)`;
  assert.ok(Buffer.byteLength(source) > 600_000);

  const result = deobfuscate(source, { name: 'large-prometheus-fixture.lua' });
  assert.equal(result.detected.prometheus, true);
  assert.equal(result.stats['decrypt.deadLiteralsRemoved'], 32000);
  assert.equal(result.validation.valid, true);
  assert.equal(result.validation.transformedOutputValid, true);
  assert.equal(result.validation.fallback, false);
  assert.match(result.code, /^return "A"\s*$/);
  parse(result.code);
});

test('unused literal fast path preserves impure initializers and captured locals', () => {
  const source = [
    'local unused = sideEffect()',
    'local captured = 41',
    'local function readCaptured() return captured end',
    'print(readCaptured())',
  ].join('\n');
  const result = deobfuscate(source, { detect: false });

  assert.equal(result.validation.transformedOutputValid, true);
  assert.match(result.code, /sideEffect\(\)/);
  assert.match(result.code, /print\(41\)/);
  parse(result.code);
});
