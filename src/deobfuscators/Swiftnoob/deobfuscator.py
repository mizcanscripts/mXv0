#!/usr/bin/env python3
"""Static payload decoder and small, bounded devirtualizer for SwiftNoob samples.

This tool never executes the input Lua. It parses only numeric tables from the Lua AST,
verifies/decodes the packed payload, then interprets a small allowlisted VM subset in a
mock environment for the supplied samples.
"""
from __future__ import annotations

import argparse
import json
import math
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

# Reuse the repository's syntax-aware parser, rather than extracting Lua tables with regex.
PROJECT_ROOT = Path(__file__).resolve().parent.parent
PARSER_DIR = PROJECT_ROOT / "mXv0-Deobfuscation-src" / "Prometheus-Rust-Deobfuscator"
if str(PARSER_DIR) not in sys.path:
    sys.path.insert(0, str(PARSER_DIR))
from prom_deobf.lua_ast import Local, Num, Table, parse, walk  # noqa: E402

OPCODE_NAMES = {
    0: "PUSH_CONST", 1: "PUSH_BOOL", 2: "PUSH_NIL", 3: "POP", 4: "DUP_TOP",
    5: "DUP_DEPTH", 6: "ENTER_SCOPE", 7: "LEAVE_SCOPE", 8: "SET_LOCAL",
    9: "DECLARE_LOCAL", 10: "GET_NAME", 11: "SET_NAME", 12: "PUSH_CLOSURE",
    13: "CALL", 14: "RETURN", 15: "RETURN_MULTRET", 16: "MARK_STACK",
    17: "RESET_STACK", 18: "PUSH_MARKED_VALUE", 19: "JUMP", 20: "JUMP_IF_FALSE_POP",
    21: "JUMP_IF_FALSE_KEEP", 22: "JUMP_IF_TRUE_KEEP", 23: "NOT", 24: "NEGATE",
    25: "LENGTH", 26: "EQ", 27: "NE", 28: "LT", 29: "LE", 30: "GT",
    31: "GE", 32: "ADD", 33: "SUB", 34: "MUL", 35: "DIV", 36: "FLOOR_DIV",
    37: "MOD", 38: "POW", 39: "CONCAT", 40: "BIT_AND", 41: "BIT_OR",
    42: "BIT_XOR", 43: "SHIFT_LEFT", 44: "SHIFT_RIGHT_ARITH", 45: "BIT_NOT",
    46: "NEW_TABLE", 47: "TABLE_SET", 48: "TABLE_GET", 49: "SAVE_REGISTER",
    50: "PUSH_REGISTER", 51: "SET_LIST", 52: "PUSH_VARARGS", 53: "NUM_FOR_CHECK",
    54: "NUM_FOR_STEP", 55: "ITERATOR_CALL", 56: "NOP", 57: "GENERIC_FOR",
    58: "STACK_SIZE", 59: "SWAP", 61: "GET_GLOBAL_CONST", 62: "SET_GLOBAL_CONST",
    63: "DEFINE_GLOBAL_CONST", 64: "SET_VARARGS_LOCAL", 65: "MARK_CLOSE",
    66: "MARK_CONST",
}


class DecodeError(Exception):
    """Raised when a sample is malformed or uses a mode not implemented here."""


def numeric_tables(source: str) -> list[tuple[str, list[int]]]:
    """Return literal numeric array tables, preserving declaration order."""
    found: list[tuple[str, list[int]]] = []
    tree = parse(source)
    for node in walk(tree):
        if not isinstance(node, Local):
            continue
        for sym, expr in zip(node.syms, node.exprs):
            if (isinstance(expr, Table)
                    and all(item.k is None and isinstance(item.v, Num) for item in expr.items)):
                found.append((sym.name or "?", [int(item.v.v) for item in expr.items]))
    return found


def bxor(a: int, b: int) -> int:
    return a ^ b


def extract_tables(source: str) -> tuple[list[int], list[int], list[int]]:
    tables = numeric_tables(source)
    payloads = [values for _, values in tables if len(values) > 512]
    seeds = [values for _, values in tables if len(values) == 16]
    opcode_maps = [values for _, values in tables if len(values) == 256]
    if len(payloads) != 1 or len(seeds) != 1 or len(opcode_maps) != 1:
        raise DecodeError(
            "expected exactly one large payload, one 16-byte seed table, and one 256-entry opcode map; "
            f"found {len(payloads)}, {len(seeds)}, {len(opcode_maps)}"
        )
    if sorted(opcode_maps[0]) != list(range(256)):
        raise DecodeError("the 256-entry opcode table is not a byte permutation")
    return payloads[0], seeds[0], opcode_maps[0]


@dataclass
class Reader:
    data: bytes
    pos: int = 0

    def u8(self) -> int:
        if self.pos >= len(self.data):
            raise DecodeError("truncated payload while reading byte")
        value = self.data[self.pos]
        self.pos += 1
        return value

    def u32(self) -> int:
        if self.pos + 4 > len(self.data):
            raise DecodeError("truncated payload while reading 32-bit word")
        value = int.from_bytes(self.data[self.pos:self.pos + 4], "big")
        self.pos += 4
        return value

    def i32(self) -> int:
        value = self.u32()
        return value - (1 << 32) if value >= (1 << 31) else value

    def string(self) -> bytes:
        length = self.u32()
        end = self.pos + length
        if end > len(self.data):
            raise DecodeError(f"truncated length-prefixed string ({length} bytes)")
        value = self.data[self.pos:end]
        self.pos = end
        return value


def decode_sample(path: Path) -> dict[str, Any]:
    source = path.read_bytes().decode("latin-1")
    encrypted, seed_table, opcode_map = extract_tables(source)

    # Outer byte-stream decryption and its rolling 32-bit integrity check.
    s1 = (seed_table[0] * 256 + seed_table[1] * 17 + seed_table[2] * 31 + 4660) % 65536
    s2 = (seed_table[3] * 256 + seed_table[4] * 17 + seed_table[5] * 31 + 57005) % 65536
    clear = bytearray()
    rolling = 5381
    for offset, encrypted_byte in enumerate(encrypted):
        s1 = (s1 * 251 + 17) % 65536
        key = (s1 // 256) ^ (s2 % 256) ^ ((offset * 31) % 256)
        value = encrypted_byte ^ key
        clear.append(value)
        if offset < len(encrypted) - 4:
            rolling = (rolling * 33 + value) & 0xFFFFFFFF
        s2 = (s2 * 197 + value + offset % 251) % 65536
    payload = bytes(clear)
    expected = int.from_bytes(payload[-4:], "big") if len(payload) >= 4 else -1
    if rolling != expected:
        raise DecodeError(f"payload checksum mismatch: computed {rolling:08x}, stored {expected:08x}")

    # The provided samples have header 1: non-hard, non-xhard, default field order.
    reader = Reader(payload)
    header = reader.u8()
    hard = header >= 10
    xhard = header >= 50
    if hard or xhard:
        raise DecodeError(
            f"header {header} selects hard/xhard VM decoding; the two supplied samples use header 1"
        )
    prototype_count = reader.u32()
    if prototype_count > 10000:
        raise DecodeError(f"unreasonable prototype count: {prototype_count}")

    # String/constant XOR layer (fn13 in the loader); environmental perturbation
    # counters are zero in this default-mode payload. No anti-analysis code is run.
    v45 = 1 + seed_table[0] % 11
    v46 = 1 + seed_table[1] % 17
    v47 = 17 + seed_table[2] % 240
    v48 = 3 + seed_table[3] % 120
    v49 = 12345 + seed_table[4] * 131 + seed_table[5] + seed_table[11] * 17
    v50 = 99 + 2 * ((seed_table[6] * 7 + seed_table[7]) % 130)
    v51 = 1 + seed_table[8] % 13
    v52 = 1 + seed_table[9] % 31
    v53 = 1 + seed_table[10] % 61

    def decode_string(data: bytes, prototype_index: int, key_index: int) -> bytes:
        state = (
            seed_table[((prototype_index * v45 + key_index * v46) % len(seed_table))]
            * 257 + prototype_index * v47 + key_index * v48 + v49
        ) % 65536
        result = bytearray()
        for i, byte_value in enumerate(data, 1):
            state = (state * v50 + ((i - 1) * v51 + v52)) % 65536
            key = (state // 256) ^ (state % 256) ^ (((i - 1) * v53) % 256)
            result.append(byte_value ^ key)
        return bytes(result)

    inverse_opcode_map: list[int | None] = [None] * 256
    for decoded_opcode, encoded_opcode in enumerate(opcode_map):
        inverse_opcode_map[encoded_opcode] = decoded_opcode

    prototypes: list[dict[str, Any]] = []
    for prototype_index in range(1, prototype_count + 1):
        proto: dict[str, Any] = {
            "index": prototype_index,
            "params": [],
            "vararg": False,
            "instructions": [],
            "constants": [],
        }
        # Default mode stores sections in params, instructions, constants order.
        for section in (1, 2, 3):
            if section == 1:
                count = reader.u32()
                if count > 100000:
                    raise DecodeError("unreasonable parameter count")
                for param_index in range(1, count + 1):
                    proto["params"].append(
                        decode_string(reader.string(), prototype_index, 1000 + param_index).decode("latin-1")
                    )
                proto["vararg"] = reader.u8() != 0
            elif section == 2:
                count = reader.u32()
                if count > 2_000_000:
                    raise DecodeError("unreasonable instruction count")
                for _ in range(count):
                    encoded_opcode = reader.u32()
                    if encoded_opcode >= len(inverse_opcode_map):
                        raise DecodeError(f"opcode out of byte range: {encoded_opcode}")
                    opcode = inverse_opcode_map[encoded_opcode]
                    if opcode is None:
                        raise DecodeError(f"opcode map has no inverse for {encoded_opcode}")
                    operands = [reader.i32() for _ in range(6)]
                    proto["instructions"].append({
                        "opcode": opcode,
                        "name": OPCODE_NAMES.get(opcode, f"UNKNOWN_{opcode}"),
                        "operands": operands,
                    })
            else:
                count = reader.u32()
                if count > 1_000_000:
                    raise DecodeError("unreasonable constant count")
                for key_index in range(1, count + 1):
                    tag = reader.u8()
                    if tag == 1:
                        value: Any = False
                    elif tag == 2:
                        value = True
                    elif tag in (3, 4):
                        raw = decode_string(reader.string(), prototype_index, key_index)
                        text = raw.decode("latin-1")
                        if tag == 3:
                            try:
                                value = float(text)
                            except ValueError:
                                value = text
                        else:
                            value = text
                    else:
                        raise DecodeError(f"unknown default-mode constant tag {tag} at {key_index}")
                    proto["constants"].append({"tag": tag, "value": value})
        prototypes.append(proto)

    if reader.pos != len(payload) - 4:
        raise DecodeError(
            f"payload layout mismatch: parsed through byte {reader.pos}, expected {len(payload) - 4} before checksum"
        )
    return {
        "input": path.name,
        "payload_len": len(payload),
        "payload_checksum": f"{expected:08x}",
        "header": header,
        "hard": hard,
        "xhard": xhard,
        "prototype_count": prototype_count,
        "payload_bytes_consumed": reader.pos,
        "prototypes": prototypes,
        "_payload": payload,
    }


def lua_quote(value: str) -> str:
    """Quote a byte-preserving Latin-1 string as a Lua double-quoted literal."""
    out = ['"']
    for char in value:
        code = ord(char)
        if char == "\\":
            out.append("\\\\")
        elif char == '"':
            out.append('\\"')
        elif char == "\n":
            out.append("\\n")
        elif char == "\r":
            out.append("\\r")
        elif char == "\t":
            out.append("\\t")
        elif code < 32 or code > 126:
            out.append(f"\\{code & 255:03d}")
        else:
            out.append(char)
    out.append('"')
    return "".join(out)


def lua_literal(value: Any) -> str:
    if value is None:
        return "nil"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return lua_quote(value)
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return str(int(value))
        return repr(value)
    return "nil"


def const_value(proto: dict[str, Any], one_based_index: int) -> Any:
    if one_based_index < 1 or one_based_index > len(proto["constants"]):
        raise DecodeError(f"constant index {one_based_index} outside 1..{len(proto['constants'])}")
    return proto["constants"][one_based_index - 1]["value"]


def name_expression(value: Any) -> str:
    if not isinstance(value, str):
        return f"_G[{lua_literal(value)}]"
    if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", value):
        return value
    return f"_G[{lua_quote(value)}]"


def devirtualize_linear(proto: dict[str, Any]) -> dict[str, Any]:
    """Recover source for the straight-line reachable opcodes used in these samples.

    It halts at the first return, so unreachable padding after it is not mistaken for
    source. Unsupported reachable control-flow/VM opcodes are reported, not executed.
    """
    stack: list[str] = []
    markers: list[int] = []
    statements: list[str] = []
    reached = 0
    terminated = False
    unsupported: str | None = None

    for pc, ins in enumerate(proto["instructions"], 1):
        reached = pc
        op = ins["opcode"]
        n, a, b, c, d, e = ins["operands"]
        if op == 0:  # PUSH_CONST
            stack.append(lua_literal(const_value(proto, n + 1)))
        elif op == 1:
            stack.append("true" if n != 0 else "false")
        elif op == 2:
            stack.append("nil")
        elif op == 3:
            if not stack:
                unsupported = f"stack underflow at instruction {pc} (POP)"
                break
            stack.pop()
        elif op == 4:
            if not stack:
                unsupported = f"stack underflow at instruction {pc} (DUP_TOP)"
                break
            stack.append(stack[-1])
        elif op == 5:
            depth = n
            if depth < 0 or depth >= len(stack):
                unsupported = f"invalid DUP_DEPTH at instruction {pc}"
                break
            stack.append(stack[-1 - depth])
        elif op == 10:
            stack.append(name_expression(const_value(proto, n + 1)))
        elif op == 13:  # CALL: n arguments, a results (-2 means all)
            if not markers:
                unsupported = f"CALL without MARK_STACK at instruction {pc}"
                break
            base = markers.pop()
            if n == -2:
                start = base
                arg_count = len(stack) - start - 1
            else:
                arg_count = n
                start = len(stack) - arg_count - 1
            if start < 0 or start >= len(stack) or arg_count < 0:
                unsupported = f"invalid CALL stack slice at instruction {pc}"
                break
            callee = stack[start]
            args = stack[start + 1:start + 1 + arg_count]
            call_text = f"{callee}({', '.join(args)})"
            del stack[start:]
            if a == 0:
                statements.append(call_text)
            elif a == -2:
                stack.append(call_text)
                unsupported = f"multi-return CALL result used at instruction {pc}"
                break
            else:
                # Retain a best-effort expression slot count; exact multi-value flow
                # is not needed for the supplied samples.
                stack.extend([f"({call_text}) -- result {i + 1}" for i in range(a)])
        elif op == 14:  # RETURN n
            if n > 0:
                if n > len(stack):
                    unsupported = f"RETURN stack underflow at instruction {pc}"
                    break
                statements.append("return " + ", ".join(stack[-n:]))
            terminated = True
            break
        elif op == 15:  # RETURN values from a saved stack marker
            if not markers:
                unsupported = f"RETURN_MULTRET without MARK_STACK at instruction {pc}"
                break
            base = markers.pop()
            statements.append("return " + ", ".join(stack[base:]) if len(stack) > base else "return")
            terminated = True
            break
        elif op == 16:
            markers.append(len(stack))
        elif op == 17:
            if not markers:
                unsupported = f"RESET_STACK without MARK_STACK at instruction {pc}"
                break
            target = markers.pop()
            del stack[target:]
        elif op == 23:
            if not stack:
                unsupported = f"stack underflow at instruction {pc} (NOT)"
                break
            stack[-1] = f"(not {stack[-1]})"
        elif op == 24:
            if not stack:
                unsupported = f"stack underflow at instruction {pc} (NEGATE)"
                break
            stack[-1] = f"(-{stack[-1]})"
        elif op == 25:
            if not stack:
                unsupported = f"stack underflow at instruction {pc} (LENGTH)"
                break
            stack[-1] = f"(#{stack[-1]})"
        elif 26 <= op <= 39:
            if len(stack) < 2:
                unsupported = f"stack underflow at instruction {pc} ({OPCODE_NAMES[op]})"
                break
            right, left = stack.pop(), stack.pop()
            operators = {
                26: "==", 27: "~=", 28: "<", 29: "<=", 30: ">", 31: ">=",
                32: "+", 33: "-", 34: "*", 35: "/", 36: "//", 37: "%",
                38: "^", 39: "..",
            }
            stack.append(f"({left} {operators[op]} {right})")
        elif op == 45:
            if not stack:
                unsupported = f"stack underflow at instruction {pc} (BIT_NOT)"
                break
            stack[-1] = f"(bit32.bnot({stack[-1]}))"
        elif op == 56:
            pass
        elif op == 59:
            if len(stack) < 2:
                unsupported = f"stack underflow at instruction {pc} (SWAP)"
                break
            stack[-1], stack[-2] = stack[-2], stack[-1]
        elif op in (6, 7):
            # Scope boundaries have no emitted syntax when no local declarations
            # or captures are present in the reachable code.
            pass
        else:
            unsupported = f"reachable {OPCODE_NAMES.get(op, f'opcode {op}')} at instruction {pc}"
            break

    source = "\n".join(statements)
    if source:
        source += "\n"
    if unsupported:
        source += f"-- Devirtualization stopped: {unsupported}.\n"
    return {
        "source": source,
        "reachable_instruction_count": reached,
        "terminated_by_return": terminated,
        "unsupported_reachable_instruction": unsupported,
        "statements": statements,
    }


@dataclass(frozen=True)
class MockFunction:
    name: str


def lua_tostring(value: Any) -> str:
    if value is None:
        return "nil"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value)


def bounded_mock(proto: dict[str, Any], max_steps: int = 2000) -> dict[str, Any]:
    """Interpret only safe literal/global/call/return operations with a fake print.

    The allowlist deliberately excludes arbitrary Python/Lua calls, file/network APIs,
    Roblox objects, and all host execution. Its only external effect is collecting a
    string for the sample's `print` call.
    """
    stack: list[Any] = []
    markers: list[int] = []
    output: list[str] = []
    env = {"print": MockFunction("print")}
    steps = 0
    for ins in proto["instructions"]:
        steps += 1
        if steps > max_steps:
            raise DecodeError("mock step budget exceeded")
        op = ins["opcode"]
        n, result_count, *_ = ins["operands"]
        if op == 0:
            stack.append(const_value(proto, n + 1))
        elif op == 1:
            stack.append(n != 0)
        elif op == 2:
            stack.append(None)
        elif op == 3:
            if not stack:
                raise DecodeError("mock stack underflow on POP")
            stack.pop()
        elif op == 4:
            if not stack:
                raise DecodeError("mock stack underflow on DUP_TOP")
            stack.append(stack[-1])
        elif op == 10:
            name = const_value(proto, n + 1)
            stack.append(env.get(name))
        elif op == 13:
            if not markers:
                raise DecodeError("mock CALL without MARK_STACK")
            base = markers.pop()
            if n == -2:
                start = base
                count = len(stack) - start - 1
            else:
                count = n
                start = len(stack) - count - 1
            if start < 0 or start >= len(stack):
                raise DecodeError("mock invalid CALL stack slice")
            function = stack[start]
            args = stack[start + 1:start + 1 + count]
            del stack[start:]
            if not isinstance(function, MockFunction) or function.name != "print":
                raise DecodeError("mock blocked a call not explicitly allowlisted (print only)")
            output.append("\t".join(lua_tostring(arg) for arg in args))
            if result_count > 0:
                stack.extend([None] * result_count)
        elif op == 14:
            return {"output": output, "steps": steps, "returned": True}
        elif op == 15:
            return {"output": output, "steps": steps, "returned": True}
        elif op == 16:
            markers.append(len(stack))
        elif op == 17:
            if not markers:
                raise DecodeError("mock RESET_STACK without MARK_STACK")
            del stack[markers.pop():]
        elif op == 56:
            pass
        else:
            raise DecodeError(
                f"mock stopped at reachable opcode {OPCODE_NAMES.get(op, op)}; not in safe allowlist"
            )
    return {"output": output, "steps": steps, "returned": False}


# Use the higher-coverage source decompiler and isolated mock for all tool runs.
from advanced_vm import bounded_mock as bounded_mock
from advanced_vm import devirtualize as devirtualize_linear


def jsonable_result(result: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in result.items() if key != "_payload"}


def safe_stem(path: Path) -> str:
    value = re.sub(r"[^A-Za-z0-9._-]+", "_", path.stem).strip("._-")
    return value or "swiftnoob_sample"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("samples", nargs="+", type=Path, help="SwiftNoob Lua samples to decode")
    parser.add_argument("--out-dir", type=Path, default=Path("swiftnoob_output"),
                        help="directory for recovered Lua, JSON and decoded payload files")
    parser.add_argument("--no-mock", action="store_true", help="skip the restricted print-only VM check")
    args = parser.parse_args()
    args.out_dir.mkdir(parents=True, exist_ok=True)

    for path in args.samples:
        result = decode_sample(path)
        devirtualized = []
        mocks = []
        for proto in result["prototypes"]:
            devirtualized.append(devirtualize_linear(proto))
            if not args.no_mock:
                mocks.append(bounded_mock(proto))
        result["devirtualization"] = devirtualized
        if not args.no_mock:
            result["bounded_mock"] = mocks

        stem = safe_stem(path)
        (args.out_dir / f"{stem}_recovered.lua").write_text(
            "\n".join(item["source"] for item in devirtualized), encoding="utf-8"
        )
        (args.out_dir / f"{stem}_decoded.json").write_text(
            json.dumps(jsonable_result(result), ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )
        (args.out_dir / f"{stem}_payload.bin").write_bytes(result["_payload"])

        print(
            f"{path.name}: checksum OK ({result['payload_checksum']}), "
            f"{result['prototype_count']} prototype(s), "
            f"{sum(len(p['instructions']) for p in result['prototypes'])} instruction(s), "
            f"recovered {sum(len(d['statements']) for d in devirtualized)} statement(s)"
        )
        if not args.no_mock:
            print(f"  restricted mock output: {mocks[0]['output']!r}; {mocks[0]['steps']} safe VM steps")
        if any(item["unsupported_reachable_instruction"] for item in devirtualized):
            print("  warning: at least one reachable instruction was not devirtualized")
        print(f"  files: {stem}_recovered.lua, {stem}_decoded.json, {stem}_payload.bin")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (DecodeError, OSError, UnicodeError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        raise SystemExit(2)
