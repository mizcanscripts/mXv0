#!/usr/bin/env python3
"""Static POTATOHOOK-style wrapper decoder with nested SwiftNoob VM recovery.

The input Lua is parsed as data only. The outer base85 decoder and nested VM decoder
are implemented in Python; neither loadstring/load nor the original source is invoked.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from pathlib import Path
from typing import Any

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DEOBFUSCATORS_DIR = PROJECT_ROOT / "src" / "deobfuscators"
PARSER_DIR = DEOBFUSCATORS_DIR / "Prometheus Rust"
SWIFTNOOB_DIR = DEOBFUSCATORS_DIR / "Swiftnoob"
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))
if str(PARSER_DIR) not in sys.path:
    sys.path.insert(0, str(PARSER_DIR))
if str(DEOBFUSCATORS_DIR) not in sys.path:
    sys.path.insert(0, str(DEOBFUSCATORS_DIR))
if str(SWIFTNOOB_DIR) not in sys.path:
    sys.path.insert(0, str(SWIFTNOOB_DIR))

from prom_deobf.lua_ast import Str, Table, parse, walk  # noqa: E402
from Swiftnoob.deobfuscator import (  # noqa: E402
    bounded_mock,
    decode_sample,
    devirtualize_linear,
)


class PotatohookDecodeError(ValueError):
    """Malformed wrapper, invalid base85 stream, or invalid nested VM."""


def decode_base85_lua(encoded: str, alphabet: str) -> bytes:
    """Decode the wrapper's custom 85-character radix stream exactly as its Lua helper.

    Full groups of five base85 digits emit four bytes. A trailing group of 2..4 digits is
    padded with digit 84 and emits one fewer byte than its digit count. A one-digit tail
    is rejected, matching the loader's nil return.
    """
    if len(alphabet) != 85 or len(set(alphabet)) != 85:
        raise PotatohookDecodeError("embedded base85 alphabet must contain 85 unique characters")
    digit = {char: value for value, char in enumerate(alphabet)}
    output = bytearray()
    accumulator = 0
    group_len = 0
    for offset, char in enumerate(encoded):
        value = digit.get(char)
        if value is None:
            raise PotatohookDecodeError(
                f"base85 input contains a character outside its alphabet at offset {offset}: {char!r}"
            )
        accumulator = accumulator * 85 + value
        group_len += 1
        if group_len == 5:
            word = accumulator & 0xFFFFFFFF
            output.extend((word >> 24 & 0xFF, word >> 16 & 0xFF, word >> 8 & 0xFF, word & 0xFF))
            accumulator = 0
            group_len = 0
    if group_len == 1:
        raise PotatohookDecodeError("invalid one-character final base85 group")
    if group_len > 1:
        for _ in range(5 - group_len):
            accumulator = accumulator * 85 + 84
        word = accumulator & 0xFFFFFFFF
        final = (word >> 24 & 0xFF, word >> 16 & 0xFF, word >> 8 & 0xFF)
        output.extend(final[:group_len - 1])
    return bytes(output)


def extract_outer_payload(source: str) -> dict[str, Any]:
    """Read the literal per-sample alphabet and the large `e` string from the AST."""
    try:
        tree = parse(source)
    except Exception as exc:
        raise PotatohookDecodeError(f"outer Lua did not parse: {exc}") from exc
    string_values = [node.v for node in walk(tree) if isinstance(node, Str)]
    alphabets = [value for value in string_values if len(value) == 85 and len(set(value)) == 85]
    if len(alphabets) != 1:
        raise PotatohookDecodeError(f"expected one 85-character alphabet; found {len(alphabets)}")

    encoded_values = []
    for node in walk(tree):
        if not isinstance(node, Table):
            continue
        for item in node.items:
            if isinstance(item.k, Str) and item.k.v == "e" and isinstance(item.v, Str):
                encoded_values.append(item.v.v)
    if len(encoded_values) != 1:
        raise PotatohookDecodeError(f"expected one literal table field `e`; found {len(encoded_values)}")
    alphabet = alphabets[0]
    encoded = encoded_values[0]
    inner = decode_base85_lua(encoded, alphabet)
    try:
        # Parsing is a syntax/integrity check only; it does not evaluate the inner chunk.
        parse(inner.decode("latin-1"))
    except Exception as exc:
        raise PotatohookDecodeError(f"decoded base85 data is not valid Lua source: {exc}") from exc
    return {
        "alphabet": alphabet,
        "alphabet_sha256": hashlib.sha256(alphabet.encode("latin-1")).hexdigest(),
        "encoded_chars": len(encoded),
        "inner_bytes": inner,
        "inner_sha256": hashlib.sha256(inner).hexdigest(),
    }


def safe_stem(path: Path) -> str:
    stem = re.sub(r"[^A-Za-z0-9._-]+", "_", path.stem).strip("._-")
    return stem or "potatohook_sample"


def json_safe(value: Any) -> Any:
    if isinstance(value, bytes):
        return {"bytes_len": len(value), "sha256": hashlib.sha256(value).hexdigest()}
    if isinstance(value, dict):
        return {str(k): json_safe(v) for k, v in value.items() if k != "_payload"}
    if isinstance(value, (list, tuple)):
        return [json_safe(item) for item in value]
    return value


def analyze_sample(path: Path, out_dir: Path, run_mock: bool = True) -> dict[str, Any]:
    original = path.read_bytes()
    source = original.decode("latin-1")
    outer = extract_outer_payload(source)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = safe_stem(path)

    inner_path = out_dir / f"{stem}_inner_swiftnoob.lua"
    inner_path.write_bytes(outer["inner_bytes"])

    try:
        nested = decode_sample(inner_path)
    except Exception as exc:
        raise PotatohookDecodeError(f"embedded SwiftNoob layer failed to decode: {exc}") from exc

    prototypes = nested["prototypes"]
    closure_cache: dict[int, Any] = {}
    devirtualization = [
        devirtualize_linear(proto, prototypes=prototypes, closure_cache=closure_cache)
        for proto in prototypes
    ]
    mocks = [bounded_mock(proto) for proto in prototypes] if run_mock else None
    # Prototype 1 is the main chunk; its closure expressions recursively include child bodies.
    recovered_source = devirtualization[0]["source"] if devirtualization else ""
    recovered_path = out_dir / f"{stem}_recovered.lua"
    recovered_path.write_text(recovered_source, encoding="utf-8")
    payload_path = out_dir / f"{stem}_payload.bin"
    payload_path.write_bytes(nested["_payload"])

    report = {
        "input": path.name,
        "input_size": len(original),
        "input_sha256": hashlib.sha256(original).hexdigest(),
        "outer_wrapper": {
            "format": "custom base85 table field `e`",
            "alphabet_length": len(outer["alphabet"]),
            "alphabet_sha256": outer["alphabet_sha256"],
            "encoded_chars": outer["encoded_chars"],
            "decoded_inner_lua_bytes": len(outer["inner_bytes"]),
            "decoded_inner_lua_sha256": outer["inner_sha256"],
        },
        "inner_swiftnoob": json_safe(nested),
        "devirtualization": devirtualization,
        "bounded_mock": mocks,
        "artifacts": {
            "inner_lua": inner_path.name,
            "recovered_lua": recovered_path.name,
            "payload_bin": payload_path.name,
        },
    }
    report_path = out_dir / f"{stem}_analysis.json"
    report["artifacts"]["analysis_json"] = report_path.name
    report_path.write_text(json.dumps(report, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", nargs="+", type=Path, help="POTATOHOOK-style wrapper files")
    parser.add_argument("--out-dir", type=Path, default=Path("potatohook_output"))
    parser.add_argument("--no-mock", action="store_true", help="skip the restricted synthetic VM check")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)
    for path in args.samples:
        report = analyze_sample(path, args.out_dir, run_mock=not args.no_mock)
        inner = report["inner_swiftnoob"]
        prototypes = inner["prototypes"]
        instruction_count = sum(len(proto["instructions"]) for proto in prototypes)
        source_statements = len(report["devirtualization"][0]["statements"]) if report["devirtualization"] else 0
        print(
            f"{path.name}: outer base85 {report['outer_wrapper']['encoded_chars']} chars -> "
            f"{report['outer_wrapper']['decoded_inner_lua_bytes']} Lua bytes; "
            f"nested checksum {inner['payload_checksum']} OK; "
            f"{inner['prototype_count']} prototype(s), {instruction_count} instruction(s), "
            f"{source_statements} recovered statement(s)"
        )
        if report["bounded_mock"]:
            for mock in report["bounded_mock"]:
                print(f"  restricted mock: {mock['steps']} steps; {len(mock['output'])} print call(s)")
        print("  artifacts:", ", ".join(report["artifacts"].values()))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, UnicodeError, PotatohookDecodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
