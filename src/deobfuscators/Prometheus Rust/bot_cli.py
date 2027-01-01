#!/usr/bin/env python3
"""JSON-reporting wrapper for the static Prometheus-Rust deobfuscator."""
import argparse
import json
import re
import sys
import threading
from pathlib import Path

from prom_deobf import LuaSyntaxError, deobfuscate, parse
from prom_deobf.decompile import DecompileError
from prom_deobf.vm import VMError

PRESET_RE = re.compile(
    r"(?:preset|strength)\s*[:=]\s*\[?\s*(Minify|Weak|Cff|Vmify|Medium|Strong)\b",
    re.IGNORECASE,
)
MARKER_RE = re.compile(
    r"^\s*--[^\n]*(?:Prometheus\s*[-_ ]?\s*Rust|PrometheusRust)[^\n]*$",
    re.IGNORECASE | re.MULTILINE,
)
LIMITATIONS = [
    "Input is statically parsed and decompiled; it is never executed.",
    "The obfuscator removes original local names and comments; names are inferred from context where possible.",
    "A successful syntax check is not a formal proof of semantic equivalence; review the result before use.",
    "Unknown VM handlers or a changed Prometheus-Rust version can leave a warning or partial output.",
]


def _atomic_write(path, data):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + ".tmp")
    tmp.write_bytes(data)
    tmp.replace(path)


def _process(args):
    input_path = Path(args.input)
    source_bytes = input_path.read_bytes()
    source = source_bytes.decode("latin-1")
    if not source.strip():
        raise ValueError("input is empty")

    marker_found = bool(MARKER_RE.search(source[:8192]))
    preset_match = PRESET_RE.search(source[:8192])
    preset = preset_match.group(1) if preset_match else None
    result = None
    parse_error = None
    warnings = []
    output = source
    output_syntax_valid = False
    validation_fallback = False

    try:
        result = deobfuscate(source, keep_names=args.keep_names, devirtualize=not args.no_devirt)
        candidate = result.source
        warnings = list(result.warnings)
        try:
            parse(candidate)
            output = candidate
            output_syntax_valid = True
        except Exception as exc:
            parse_error = str(exc)
            validation_fallback = True
            warnings.append("decompiled output failed the final parser check; original source was preserved: " + parse_error)
            try:
                parse(source)
                output_syntax_valid = True
            except Exception:
                output_syntax_valid = False
    except (OSError, LuaSyntaxError, VMError, DecompileError, RecursionError, MemoryError, ValueError) as exc:
        parse_error = str(exc)[:500]
        warnings.append("deobfuscation could not complete: " + parse_error)
        try:
            parse(source)
            output_syntax_valid = True
        except Exception:
            output_syntax_valid = False

    changed = output != source
    transformed_valid = changed and output_syntax_valid and not validation_fallback
    if not output_syntax_valid:
        status = "passthrough"
    elif validation_fallback or not changed:
        status = "no-change"
    elif warnings:
        status = "partial"
    else:
        status = "deobfuscated"

    output_bytes = output.encode("latin-1", errors="backslashreplace")
    _atomic_write(args.out, output_bytes)
    report = {
        "tool": "Prometheus-Rust full static deobfuscator/decompiler",
        "mode": "static parsing and decompilation; input is not executed",
        "recognized": marker_found,
        "recognition": "Prometheus-Rust marker" if marker_found else "marker not confirmed",
        "preset": preset,
        "profile": "Prometheus-Rust source and register-VM decompilation",
        "status": status,
        "changed": changed,
        "outputSyntaxValid": output_syntax_valid,
        "transformedOutputValid": transformed_valid,
        "validationFallback": validation_fallback,
        "sourceBytes": len(source_bytes),
        "outputBytes": len(output_bytes),
        "actions": list(result.steps) if result is not None else [],
        "warnings": warnings,
        "parseError": parse_error,
        "limitations": LIMITATIONS,
        "inputName": input_path.name[:100],
    }
    _atomic_write(args.report, json.dumps(report, ensure_ascii=False, indent=2).encode("utf-8"))
    if args.disasm and result is not None:
        disasm = "\n\n".join(result.disassembly)
        _atomic_write(args.disasm, (disasm + ("\n" if disasm else "")).encode("utf-8", errors="backslashreplace"))
    if not args.quiet:
        for step in report["actions"]:
            print("  - " + str(step))
        for warning in warnings:
            print("warning: " + str(warning))
        print("wrote " + str(args.out))
    return 0 if output_syntax_valid else 2


def main():
    parser = argparse.ArgumentParser(description="Statically deobfuscate Lua/Luau produced by Prometheus-Rust.")
    parser.add_argument("input", help="obfuscated Lua/Luau source")
    parser.add_argument("--out", required=True, help="output Lua/Luau file")
    parser.add_argument("--report", required=True, help="JSON report file")
    parser.add_argument("--disasm", help="optional VM disassembly output")
    parser.add_argument("--keep-names", action="store_true")
    parser.add_argument("--no-devirt", action="store_true")
    parser.add_argument("-q", "--quiet", action="store_true")
    return _process(parser.parse_args())


def _thread_main():
    try:
        code[0] = main()
    except SystemExit as exc:
        code[0] = exc.code if isinstance(exc.code, int) else 2
    except Exception as exc:
        print("error: %s: %s" % (type(exc).__name__, exc), file=sys.stderr)
        code[0] = 2


if __name__ == "__main__":
    sys.setrecursionlimit(20000)
    try:
        threading.stack_size(200 * 1024 * 1024)
    except (ValueError, RuntimeError):
        pass
    code = [2]
    worker = threading.Thread(target=_thread_main)
    worker.start()
    worker.join()
    sys.exit(code[0])
