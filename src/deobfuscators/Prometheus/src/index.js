'use strict';

const { parse } = require('./lua/parser');
const { unparse } = require('./lua/unparse');
const { Context, STEPS, run } = require('./pipeline');
const { identify } = require('./detect/prometheus');

class NotPrometheusError extends Error {
  constructor(report) {
    super(`unsupported Prometheus payload: ${report.reasons.join('; ')}`);
    this.name = 'NotPrometheusError';
    this.report = report;
  }
}

function validateOutput(context, original, name = 'chunk') {
  try {
    const code = context.source();
    parse(code, { name: `${name} (deobfuscated output)` });
    return {
      code,
      validation: {
        valid: true,
        transformedOutputValid: true,
        fallback: false,
        error: null,
      },
    };
  } catch (error) {
    const message = error && error.message ? error.message : String(error);
    // Keep the exposed AST/context in sync with the source that is returned.
    // `source` parsed successfully before any passes were run.
    context.chunk = parse(original, { name });
    context.resolved = null;
    context.resolve();
    context.warn(`output syntax validation failed; original input returned unchanged: ${message}`);
    context.bump('validation.fallback');
    return {
      code: original,
      validation: {
        // The original has already passed the parser above. Returning it is
        // safer than publishing a transformed chunk with a syntax defect.
        valid: true,
        transformedOutputValid: false,
        fallback: true,
        error: message,
      },
    };
  }
}

function deobfuscate(source, options = {}) {
  const name = options.name || 'chunk';
  let chunk = null;
  let unparsable = null;
  try {
    chunk = parse(source, { name });
  } catch (error) {
    unparsable = error;
  }
  let report = null;
  if (options.detect !== false) {
    report = identify(source, chunk);
    if (!report.prometheus) throw new NotPrometheusError(report);
  }
  if (unparsable) throw unparsable;
  const context = run(chunk, options);
  const checked = validateOutput(context, source, name);
  return {
    code: checked.code,
    validation: checked.validation,
    chunk: context.chunk,
    notes: context.notes,
    warnings: context.warnings,
    stats: context.stats,
    context,
    detected: report,
  };
}

module.exports = {
  deobfuscate,
  validateOutput,
  NotPrometheusError,
  identify,
  parse,
  unparse,
  run,
  Context,
  STEPS,
  ast: require('./lua/ast'),
  detect: require('./vm/detect').detect,
  liftVm: require('./vm/lift').liftVm,
};
