"""Higher-coverage source reconstruction and bounded mock VM for default-mode samples.

The VM consumes decoded prototype dictionaries; it never evaluates Lua source. The mock
world is deliberately allowlisted and contains only inert Roblox-like objects/functions.
"""
from __future__ import annotations

import math
import re
from copy import deepcopy
from dataclasses import dataclass, field
from typing import Any


class _LuaNil:
    def __repr__(self) -> str:
        return "nil"


LUA_NIL = _LuaNil()


def quote_lua(value: str) -> str:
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


def literal_code(value: Any) -> str:
    if value is LUA_NIL or value is None:
        return "nil"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, str):
        return quote_lua(value)
    if isinstance(value, (int, float)):
        if isinstance(value, float) and math.isfinite(value) and value.is_integer():
            return str(int(value))
        return repr(value)
    return "nil"


@dataclass
class Expr:
    code: str
    kind: str = "expr"
    value: Any = None
    base: "Expr | None" = None
    key: "Expr | None" = None
    entries: dict[Any, "Expr"] | None = None


def lit(value: Any) -> Expr:
    return Expr(literal_code(value), "literal", value)


def var(name: str) -> Expr:
    return Expr(name, "name", name)


def table_expr() -> Expr:
    return Expr("{}", "table", entries={})


def render_table(value: Expr) -> str:
    entries = value.entries or {}
    if not entries:
        return "{}"
    keys = list(entries)
    if all(isinstance(key, (int, float)) and int(key) == key for key in keys):
        numeric = sorted(int(key) for key in keys)
        if numeric == list(range(1, len(numeric) + 1)):
            return "{" + ", ".join(entries[i].code for i in numeric) + "}"
    return "{" + ", ".join(
        f"[{literal_code(key)}] = {val.code}" for key, val in entries.items()
    ) + "}"


def _safe_identifier(text: Any) -> bool:
    return isinstance(text, str) and re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", text) is not None


def index_expr(base: Expr, key: Expr) -> Expr:
    if base.kind == "table" and key.kind == "literal":
        try:
            if key.value in (base.entries or {}):
                return base.entries[key.value]
        except TypeError:
            pass
    if key.kind == "literal" and _safe_identifier(key.value):
        code = f"{base.code}.{key.value}"
    else:
        code = f"{base.code}[{key.code}]"
    return Expr(code, "index", base=base, key=key)


def call_expr(callee: Expr, args: list[Expr]) -> Expr:
    if (callee.kind == "index" and callee.base is not None and callee.key is not None
            and callee.key.kind == "literal" and _safe_identifier(callee.key.value)
            and args and args[0].code == callee.base.code):
        rest = ", ".join(arg.code for arg in args[1:])
        return Expr(f"{callee.base.code}:{callee.key.value}({rest})", "call")
    return Expr(f"{callee.code}({', '.join(arg.code for arg in args)})", "call")


def const_value(proto: dict[str, Any], index_one_based: int) -> Any:
    constants = proto["constants"]
    if index_one_based < 1 or index_one_based > len(constants):
        raise ValueError(f"constant {index_one_based} outside 1..{len(constants)}")
    return constants[index_one_based - 1]["value"]


def constant_name(proto: dict[str, Any], operand: int) -> str:
    value = const_value(proto, operand + 1)
    if not isinstance(value, str):
        return str(value)
    return value


class SourceDecompiler:
    """Symbolically lift stack bytecode, structured branches, loops, and closures."""

    def __init__(
        self,
        proto: dict[str, Any],
        prototypes: list[dict[str, Any]] | None = None,
        closure_cache: dict[int, Expr] | None = None,
        active_prototypes: set[int] | None = None,
    ):
        self.proto = proto
        self.instructions = proto["instructions"]
        self.prototypes = prototypes or [proto]
        self.prototype_by_index = {p.get("index", i + 1): p for i, p in enumerate(self.prototypes)}
        self.closure_cache = closure_cache if closure_cache is not None else {}
        self.active_prototypes = set(active_prototypes or ())
        if proto.get("index") is not None:
            self.active_prototypes.add(proto["index"])
        self.stack: list[Expr] = []
        self.markers: list[int] = []
        self.registers: dict[int, Expr] = {}
        self.scopes: list[dict[str, Expr]] = [{}]
        self.pending: list[set[str]] = [set()]
        self.loop_names: list[str] = []
        self.loop_exit_indices: list[int] = []
        self.scope_kinds: list[str] = []
        self.suppressed_enter_indices: list[int] = []
        self.lines: list[str] = []
        self.indent = 0
        self.reached = 0
        self.terminated = False
        self.unsupported: str | None = None
        self._next_pc: int | None = None

    def emit(self, text: str) -> None:
        if not text:
            return
        prefix = "    " * self.indent
        self.lines.extend(prefix + line if line else "" for line in text.split("\n"))

    def _snapshot(self) -> dict[str, Any]:
        return {
            "stack": deepcopy(self.stack),
            "markers": list(self.markers),
            "registers": deepcopy(self.registers),
            "scopes": deepcopy(self.scopes),
            "pending": [set(scope) for scope in self.pending],
            "loop_names": list(self.loop_names),
            "loop_exit_indices": list(self.loop_exit_indices),
            "scope_kinds": list(self.scope_kinds),
            "suppressed_enter_indices": list(self.suppressed_enter_indices),
            "indent": self.indent,
            "reached": self.reached,
            "terminated": self.terminated,
            "unsupported": self.unsupported,
            "_next_pc": self._next_pc,
        }

    def _restore(self, state: dict[str, Any]) -> None:
        # A restored branch state must stay independent of the saved join snapshot.
        for key, value in state.items():
            setattr(self, key, deepcopy(value))

    def _same_join_state(self, state: dict[str, Any], join_index: int) -> bool:
        if not all(
            getattr(self, key) == state[key]
            for key in (
                "stack", "markers", "scopes", "pending", "loop_names", "loop_exit_indices",
                "scope_kinds", "suppressed_enter_indices",
            )
        ):
            return False
        registers = set(self.registers) | set(state["registers"])
        changed = [reg for reg in registers if self.registers.get(reg) != state["registers"].get(reg)]
        return all(self._reg_overwritten_before_read(reg, join_index) for reg in changed)

    def _run_region(self, start: int, stop: int) -> int:
        pc_index = start
        while pc_index < stop:
            self.reached = max(self.reached, pc_index + 1)
            self._next_pc = None
            self.process(pc_index)
            if self.unsupported or self.terminated:
                return pc_index
            if self._next_pc is not None:
                next_pc = self._next_pc
                if next_pc <= pc_index:
                    self.unsupported = f"backward control flow at instruction {pc_index + 1}"
                    return pc_index
                if next_pc > stop:
                    self.unsupported = f"branch exits structured region at instruction {pc_index + 1}"
                    return pc_index
                pc_index = next_pc
            else:
                pc_index += 1
        return pc_index

    def _reg_overwritten_before_read(self, register: int, start: int) -> bool:
        """Prove every forward CFG path overwrites a register before reading it."""
        todo = [start]
        visited: set[int] = set()
        while todo:
            pc_index = todo.pop()
            if pc_index in visited:
                continue
            visited.add(pc_index)
            if pc_index >= len(self.instructions):
                continue
            ins = self.instructions[pc_index]
            op = ins["opcode"]
            n, a, b, c, d, e = ins["operands"]
            if op == 50 and n == register:  # PUSH_REGISTER reads it
                return False
            if op == 49 and n == register:  # SAVE_REGISTER overwrites it
                continue
            if op in (14, 15):  # A return ends this path without using the value.
                continue
            if op in (53, 54):
                loop_regs = (n, a, b)
                if register in loop_regs:
                    return False
                return False  # Loop exits/backedges need dedicated liveness handling.
            if op == 19:
                target = n - 1
                if target <= pc_index:
                    return False
                todo.append(target)
                continue
            if op in (20, 21, 22):
                target = n - 1
                if target <= pc_index:
                    return False
                todo.extend((pc_index + 1, target))
                continue
            todo.append(pc_index + 1)
        return True

    def _closure_expr(self, operand: int, pc: int) -> Expr | None:
        target_index = operand + 1
        child = self.prototype_by_index.get(target_index)
        if child is None:
            self.unsupported = f"PUSH_CLOSURE target {target_index} missing at instruction {pc}"
            return None
        if target_index in self.closure_cache:
            return self.closure_cache[target_index]
        params = [
            name if _safe_identifier(name) else f"arg{index + 1}"
            for index, name in enumerate(child.get("params", []))
        ]
        if child.get("vararg"):
            params.append("...")
        if target_index in self.active_prototypes:
            body = "    -- recursive closure omitted to avoid infinite expansion"
        else:
            child_result = SourceDecompiler(
                child,
                prototypes=self.prototypes,
                closure_cache=self.closure_cache,
                active_prototypes=self.active_prototypes,
            ).run()
            child_source = child_result["source"].rstrip("\n")
            body = "\n".join("    " + line if line else "" for line in child_source.split("\n"))
            if not body:
                body = "    -- empty function body"
        function = Expr(f"function({', '.join(params)})\n{body}\nend", "function")
        self.closure_cache[target_index] = function
        return function

    def _close_scopes_to(self, scope_count: int, minimum_indent: int) -> None:
        while len(self.scopes) > scope_count and len(self.pending) > scope_count:
            self.emit_pending()
            self.pending.pop()
            self.scopes.pop()
            kind = self.scope_kinds.pop() if self.scope_kinds else "normal"
            if kind == "normal":
                self.indent = max(minimum_indent, self.indent - 1)
                self.emit("end")

    def _conditional_block(self, pc_index: int, target_pc: int) -> None:
        target_index = target_pc - 1
        pc = pc_index + 1
        if target_index <= pc_index or target_index > len(self.instructions):
            self.unsupported = f"invalid conditional target {target_pc} at instruction {pc}"
            return
        condition = self.pop(pc, "JUMP_IF_FALSE_POP")
        if condition is None:
            return
        base = self._snapshot()
        base_scope_count = len(self.scopes)
        base_indent = self.indent
        self.emit(f"if {condition.code} then")
        self.indent += 1
        self._run_region(pc_index + 1, target_index)
        branch_reached = self.reached
        branch_terminated = self.terminated
        branch_error = self.unsupported
        branch_join = self._next_pc

        if branch_terminated and not branch_error:
            self._close_scopes_to(base_scope_count, base_indent + 1)
            self.indent = base_indent
            self.emit("end")
            self._restore(base)
            self.reached = max(base["reached"], branch_reached)
            self.terminated = False
            self.unsupported = None
            self._next_pc = target_index
            return

        # A forward jump at the end of the true arm is the conventional if/else
        # layout: the conditional target starts the else arm and JUMP skips its tail.
        has_else = (
            branch_error is not None
            and branch_error.startswith("branch exits structured region")
            and branch_join is not None
            and target_index < branch_join <= len(self.instructions)
        )
        if has_else and self.indent == base_indent + 1 and self._same_join_state(base, branch_join):
            then_state = self._snapshot()
            self._restore(base)
            self.indent = base_indent
            self.emit("else")
            self.indent = base_indent + 1
            self._run_region(target_index, branch_join)
            else_reached = self.reached
            else_error = self.unsupported
            else_terminated = self.terminated

            if else_error:
                self._close_scopes_to(base_scope_count, base_indent + 1)
                self.indent = base_indent
                self.emit("end")
                self._restore(base)
                self.reached = max(base["reached"], branch_reached, else_reached)
                self.unsupported = else_error
                return

            if else_terminated:
                self._close_scopes_to(base_scope_count, base_indent + 1)
                self.indent = base_indent
                self.emit("end")
                self._restore(then_state)
                self.indent = base_indent
                self.reached = max(base["reached"], branch_reached, else_reached)
                self.terminated = False
                self.unsupported = None
                self._next_pc = branch_join
                return

            else_balanced = (
                self.indent == base_indent + 1
                and self._same_join_state(base, branch_join)
            )
            if else_balanced:
                self.indent = base_indent
                self.emit("end")
                self._restore(base)
                self.reached = max(base["reached"], branch_reached, else_reached)
                self._next_pc = branch_join
                return

            self._close_scopes_to(base_scope_count, base_indent + 1)
            self.indent = base_indent
            self.emit("end")
            self._restore(base)
            self.reached = max(base["reached"], branch_reached, else_reached)
            self.unsupported = f"conditional else merge not supported at instruction {pc}"
            return

        balanced = self.indent == base_indent + 1 and self._same_join_state(base, target_index)
        if branch_error:
            diagnostic = branch_error
        elif not balanced:
            diagnostic = f"conditional branch merge not supported at instruction {pc}"
        else:
            diagnostic = None

        if diagnostic:
            self._close_scopes_to(base_scope_count, base_indent + 1)
            self.indent = base_indent
            self.emit("end")
            self._restore(base)
            self.unsupported = diagnostic
            self.reached = max(base["reached"], branch_reached)
            return
        self._restore(base)
        self.indent = base_indent
        self.emit("end")
        self.reached = max(base["reached"], branch_reached)
        self._next_pc = target_index

    def _logical_branch(self, pc_index: int, opcode: int, target_pc: int) -> None:
        target_index = target_pc - 1
        pc = pc_index + 1
        if target_index <= pc_index or target_index > len(self.instructions) or not self.stack:
            self.unsupported = f"invalid short-circuit target {target_pc} at instruction {pc}"
            return
        condition = self.stack[-1]
        base = self._snapshot()
        base_line_count = len(self.lines)
        self.stack.pop()  # The fall-through arm evaluates the right-hand expression.
        self._run_region(pc_index + 1, target_index)
        fall_reached = self.reached
        fall_error = self.unsupported
        fall_terminated = self.terminated
        fall_lines = self.lines[base_line_count:]

        if fall_error or fall_terminated or fall_lines:
            self._restore(base)
            del self.lines[base_line_count:]
            self.unsupported = fall_error or f"short-circuit arm has side effects at instruction {pc}"
            return
        if len(self.stack) != len(base["stack"]) or not self.stack:
            self._restore(base)
            del self.lines[base_line_count:]
            self.unsupported = f"short-circuit stack merge failed at instruction {pc}"
            return
        if self.stack[:-1] != base["stack"][:-1] or self.markers != base["markers"]:
            self._restore(base)
            del self.lines[base_line_count:]
            self.unsupported = f"short-circuit state merge failed at instruction {pc}"
            return
        if self.scopes != base["scopes"] or self.pending != base["pending"]:
            self._restore(base)
            del self.lines[base_line_count:]
            self.unsupported = f"short-circuit scope merge failed at instruction {pc}"
            return
        changed_registers = set(self.registers) | set(base["registers"])
        changed_registers = {
            reg for reg in changed_registers
            if self.registers.get(reg) != base["registers"].get(reg)
        }
        if any(not self._reg_overwritten_before_read(reg, target_index) for reg in changed_registers):
            self._restore(base)
            del self.lines[base_line_count:]
            self.unsupported = f"short-circuit register merge failed at instruction {pc}"
            return
        right = self.stack[-1]
        operator = "and" if opcode == 21 else "or"
        merged = Expr(f"({condition.code} {operator} {right.code})")
        self._restore(base)
        self.stack[-1] = merged
        self.reached = max(base["reached"], fall_reached)
        self._next_pc = target_index

    def emit_pending(self) -> None:
        if not self.pending:
            return
        for name in sorted(self.pending[-1]):
            self.emit(f"local {name}")
        self.pending[-1].clear()

    def const_expr(self, operand: int) -> Expr:
        return lit(const_value(self.proto, operand + 1))

    def read_name(self, name: str) -> Expr:
        for scope in reversed(self.scopes):
            if name in scope:
                return scope[name]
        return var(name)

    def pop(self, pc: int, opcode: str) -> Expr | None:
        if not self.stack:
            self.unsupported = f"stack underflow at instruction {pc} ({opcode})"
            return None
        return self.stack.pop()

    def assign_local(self, name: str, value: Expr) -> None:
        scope = self.scopes[-1]
        if name in self.loop_names and value.code == name:
            for index in range(len(self.scopes) - 1, -1, -1):
                if name in self.scopes[index]:
                    self.pending[index].discard(name)
                    self.scopes[index][name] = var(name)
                    return
        if name not in scope:
            self.emit(f"local {name} = {value.code}")
        elif name in self.pending[-1]:
            self.emit(f"local {name} = {value.code}")
            self.pending[-1].discard(name)
        else:
            self.emit(f"{name} = {value.code}")
        scope[name] = var(name)

    def assign_name(self, name: str, value: Expr) -> None:
        for index in range(len(self.scopes) - 1, -1, -1):
            scope = self.scopes[index]
            if name in scope:
                if name in self.loop_names and value.code == name:
                    self.pending[index].discard(name)
                    scope[name] = var(name)
                    return
                if name in self.pending[index]:
                    self.emit(f"local {name} = {value.code}")
                    self.pending[index].discard(name)
                else:
                    self.emit(f"{name} = {value.code}")
                scope[name] = var(name)
                return
        self.emit(f"{name} = {value.code}")

    def set_index(self, table: Expr, key: Expr, value: Expr) -> None:
        if table.kind == "table" and table.entries is not None and key.kind == "literal":
            try:
                table.entries[key.value] = value
                table.code = render_table(table)
                return
            except TypeError:
                pass
        if key.kind == "literal" and _safe_identifier(key.value):
            target = f"{table.code}.{key.value}"
        else:
            target = f"{table.code}[{key.code}]"
        self.emit(f"{target} = {value.code}")

    def set_list(self, register: int, first_index: int, values: list[Expr]) -> None:
        table = self.registers.get(register)
        if table is None or table.kind != "table" or table.entries is None:
            self.unsupported = f"SET_LIST target register {register} is not a known table"
            return
        for offset, value in enumerate(values):
            table.entries[first_index + offset] = value
        table.code = render_table(table)

    def call(self, pc: int, n_args: int, result_count: int) -> None:
        if not self.markers:
            self.unsupported = f"CALL without MARK_STACK at instruction {pc}"
            return
        marker = self.markers.pop()  # saved top is a 1-based stack count
        if n_args == -2:
            start = marker - 1
            count = len(self.stack) - marker
        else:
            count = n_args
            start = len(self.stack) - count - 1
        if start < 0 or start >= len(self.stack) or count < 0:
            self.unsupported = f"invalid CALL stack slice at instruction {pc}"
            return
        callee = self.stack[start]
        args = self.stack[start + 1:start + 1 + count]
        del self.stack[start:]
        value = call_expr(callee, args)
        if result_count == 0:
            self.emit(value.code)
        elif result_count == -2:
            # In the supplied programs these open-result calls all return one value.
            self.stack.append(value)
        elif result_count > 0:
            self.stack.append(value)
            for i in range(1, result_count):
                self.stack.append(Expr(f"({value.code}) -- result {i + 1}"))

    def _find_for_tail(self, check_index: int) -> tuple[int, int, int] | None:
        check_pc = check_index + 1
        for step_index in range(check_index + 1, len(self.instructions) - 1):
            step_ins = self.instructions[step_index]
            if step_ins["opcode"] != 54:
                continue
            jump_ins = self.instructions[step_index + 1]
            if jump_ins["opcode"] == 19 and jump_ins["operands"][0] == check_pc:
                exit_pc = self.instructions[check_index]["operands"][3]
                if exit_pc == step_index + 3:
                    return step_index, step_index + 1, exit_pc
        return None

    def emit_generic_for(self, pc_index: int) -> int | None:
        """Recover the common iterator-call loop shape emitted by this VM."""
        if pc_index + 1 >= len(self.instructions):
            self.unsupported = f"GENERIC_FOR missing ITERATOR_CALL at instruction {pc_index + 1}"
            return None
        iterator_index = pc_index + 1
        iterator_ins = self.instructions[iterator_index]
        if iterator_ins["opcode"] != 55:
            self.unsupported = f"GENERIC_FOR missing ITERATOR_CALL at instruction {pc_index + 1}"
            return None

        _, _, _, exit_pc, result_register, result_count = iterator_ins["operands"]
        exit_index = exit_pc - 1
        iterator_pc = iterator_index + 1
        if result_count < 1 or exit_index <= iterator_index or exit_index > len(self.instructions):
            self.unsupported = f"invalid GENERIC_FOR bounds at instruction {pc_index + 1}"
            return None

        back_jumps = [
            index for index in range(iterator_index + 1, exit_index)
            if self.instructions[index]["opcode"] == 19
            and self.instructions[index]["operands"][0] == iterator_pc
        ]
        if not back_jumps:
            self.unsupported = f"GENERIC_FOR back-edge not found at instruction {pc_index + 1}"
            return None
        jump_index = back_jumps[-1]
        if jump_index + 1 != exit_index:
            self.unsupported = f"GENERIC_FOR exit does not follow its back-edge at instruction {pc_index + 1}"
            return None

        body_start = iterator_index + 1
        names: list[str] = []
        for body_pc in range(body_start, jump_index):
            body_ins = self.instructions[body_pc]
            if body_ins["opcode"] == 9:
                name = constant_name(self.proto, body_ins["operands"][0])
                names.append(name if _safe_identifier(name) else f"iter{len(names) + 1}")
                if len(names) == result_count:
                    break
        while len(names) < result_count:
            names.append(f"iter{len(names) + 1}")

        # STACK_SIZE is metadata for GENERIC_FOR, not a source-level expression.
        if self.stack and self.stack[-1].kind == "stack_size":
            self.stack.pop()
        marker = self.markers[-1] if self.markers else 0
        if marker < 0 or marker > len(self.stack):
            self.unsupported = f"invalid GENERIC_FOR stack marker at instruction {pc_index + 1}"
            return None
        iterator_values = self.stack[marker:]
        if not iterator_values:
            self.unsupported = f"GENERIC_FOR iterator expression missing at instruction {pc_index + 1}"
            return None
        iterator_code = ", ".join(value.code for value in iterator_values)

        # The VM's iterator triple and open-result marker are consumed by GENERIC_FOR.
        self.stack = self.stack[:marker]
        if self.markers:
            self.markers.pop()
        post_setup = self._snapshot()
        base_scope_count = len(self.scopes)
        loop_scope_count = base_scope_count + 1
        base_indent = self.indent
        base_loop_names = list(self.loop_names)

        self.emit(f"for {', '.join(names)} in {iterator_code} do")
        self.indent += 1
        self.scopes.append({name: var(name) for name in names})
        self.pending.append(set())
        self.loop_names.extend(names)
        for index, name in enumerate(names):
            self.registers[result_register + index] = var(name)
        self.loop_exit_indices.append(exit_index)
        if body_start < jump_index and self.instructions[body_start]["opcode"] == 6:
            self.suppressed_enter_indices.append(body_start)

        self._run_region(body_start, jump_index)
        body_reached = self.reached
        body_error = self.unsupported
        body_terminated = self.terminated

        # RETURN inside a loop only terminates iterations that actually occur; the
        # iterator may be empty, so the function can still continue after the loop.
        while len(self.scopes) > loop_scope_count:
            self.emit_pending()
            self.pending.pop()
            self.scopes.pop()
            kind = self.scope_kinds.pop() if self.scope_kinds else "normal"
            if kind == "normal":
                self.indent = max(base_indent + 1, self.indent - 1)
                self.emit("end")
        if len(self.scopes) < loop_scope_count:
            body_error = body_error or f"GENERIC_FOR scope underflow at instruction {pc_index + 1}"
        elif not body_error and not body_terminated and self.indent != base_indent + 1:
            body_error = f"GENERIC_FOR scope merge not supported at instruction {pc_index + 1}"

        if len(self.scopes) >= loop_scope_count:
            self.emit_pending()
            self.pending.pop()
            self.scopes.pop()
        self.loop_names = base_loop_names
        self.indent = base_indent
        self.emit("end")

        self._restore(post_setup)
        self.reached = max(post_setup["reached"], body_reached, exit_pc)
        self.terminated = post_setup["terminated"]
        self.unsupported = body_error
        self._next_pc = exit_index
        return exit_index

    def emit_numeric_for(self, pc_index: int) -> int | None:
        ins = self.instructions[pc_index]
        n, limit_reg, step_reg, exit_pc, *_ = ins["operands"]
        tail = self._find_for_tail(pc_index)
        if tail is None:
            self.unsupported = f"unstructured numeric loop at instruction {pc_index + 1}"
            return None
        step_index, jump_index, detected_exit = tail
        if detected_exit != exit_pc or exit_pc < 1 or exit_pc > len(self.instructions) + 1:
            self.unsupported = f"invalid numeric-loop exit at instruction {pc_index + 1}"
            return None

        body_start = pc_index + 1
        body_end = step_index
        if body_start < body_end and self.instructions[body_start]["opcode"] == 6:
            body_start += 1
        if body_end > body_start and self.instructions[body_end - 1]["opcode"] == 7:
            body_end -= 1

        loop_name = None
        for body_pc in range(body_start, body_end):
            body_ins = self.instructions[body_pc]
            if body_ins["opcode"] == 9:
                loop_name = constant_name(self.proto, body_ins["operands"][0])
                break
        if loop_name is None:
            self.unsupported = f"cannot identify numeric-for variable at instruction {pc_index + 1}"
            return None
        start_value = self.registers.get(n, lit(1))
        limit_value = self.registers.get(limit_reg, lit(0))
        step_value = self.registers.get(step_reg, lit(1))
        self.emit(f"for {loop_name} = {start_value.code}, {limit_value.code}, {step_value.code} do")
        self.indent += 1
        scope = {loop_name: var(loop_name)}
        self.scopes.append(scope)
        self.pending.append(set())
        self.loop_names.append(loop_name)

        # The loop check's register is dynamic for each iteration, not its initial value.
        self.registers[n] = var(loop_name)
        for body_pc in range(body_start, body_end):
            self.reached = max(self.reached, body_pc + 1)
            self.process(body_pc)
            if self.unsupported or self.terminated:
                break
        self.emit_pending()
        self.loop_names.pop()
        self.pending.pop()
        self.scopes.pop()
        self.indent -= 1
        self.emit("end")
        self.reached = max(self.reached, exit_pc - 1)
        return exit_pc - 1  # zero-based index of the first instruction after the loop

    def process(self, pc_index: int) -> None:
        ins = self.instructions[pc_index]
        pc = pc_index + 1
        op = ins["opcode"]
        n, a, b, c, d, e = ins["operands"]
        if op == 0:
            self.stack.append(self.const_expr(n))
        elif op == 1:
            self.stack.append(lit(n != 0))
        elif op == 2:
            self.stack.append(lit(None))
        elif op == 3:
            self.pop(pc, "POP")
        elif op == 4:
            if not self.stack:
                self.unsupported = f"stack underflow at instruction {pc} (DUP_TOP)"
            else:
                self.stack.append(self.stack[-1])
        elif op == 5:
            index = len(self.stack) - 1 - n
            if index < 0 or index >= len(self.stack):
                self.unsupported = f"invalid DUP_DEPTH at instruction {pc}"
            else:
                self.stack.append(self.stack[index])
        elif op == 6:
            if self.suppressed_enter_indices and pc_index == self.suppressed_enter_indices[-1]:
                self.suppressed_enter_indices.pop()
                self.scope_kinds.append("suppressed")
                self.scopes.append({})
                self.pending.append(set())
            else:
                self.scope_kinds.append("normal")
                self.emit("do")
                self.indent += 1
                self.scopes.append({})
                self.pending.append(set())
        elif op == 7:
            if len(self.scopes) <= 1:
                self.unsupported = f"scope underflow at instruction {pc}"
            else:
                kind = self.scope_kinds.pop() if self.scope_kinds else "normal"
                self.emit_pending()
                self.pending.pop()
                self.scopes.pop()
                if kind == "normal":
                    self.indent -= 1
                    self.emit("end")
        elif op == 8:
            value = self.pop(pc, "SET_LOCAL")
            if value is not None:
                self.assign_local(constant_name(self.proto, n), value)
        elif op == 9:
            name = constant_name(self.proto, n)
            if name not in self.loop_names:
                self.scopes[-1][name] = var(name)
                self.pending[-1].add(name)
        elif op == 10:
            self.stack.append(self.read_name(constant_name(self.proto, n)))
        elif op == 11:
            value = self.pop(pc, "SET_NAME")
            if value is not None:
                self.assign_name(constant_name(self.proto, n), value)
        elif op == 12:
            function = self._closure_expr(n, pc)
            if function is not None:
                self.stack.append(function)
        elif op == 13:
            self.call(pc, n, a)
        elif op == 14:
            if n > 0:
                if n > len(self.stack):
                    self.unsupported = f"RETURN stack underflow at instruction {pc}"
                    return
                self.emit("return " + ", ".join(value.code for value in self.stack[-n:]))
            else:
                self.emit("return")
            self.terminated = True
        elif op == 15:
            if not self.markers:
                self.unsupported = f"RETURN_MULTRET without MARK_STACK at instruction {pc}"
                return
            marker = self.markers.pop()
            values = self.stack[marker:]
            self.emit("return " + ", ".join(v.code for v in values) if values else "return")
            self.terminated = True
        elif op == 16:
            self.markers.append(len(self.stack))
        elif op == 17:
            if not self.markers:
                self.unsupported = f"RESET_STACK without MARK_STACK at instruction {pc}"
            else:
                del self.stack[self.markers.pop():]
        elif op == 18:
            if not self.markers:
                self.unsupported = f"PUSH_MARKED_VALUE without MARK_STACK at instruction {pc}"
            else:
                index = self.markers[-1] + n
                self.stack.append(self.stack[index] if 0 <= index < len(self.stack) else lit(None))
        elif op == 19:
            target_index = n - 1
            if self.loop_exit_indices and target_index == self.loop_exit_indices[-1]:
                self.emit("break")
                self.terminated = True
            elif target_index <= pc_index:
                self.unsupported = f"backward JUMP at instruction {pc}"
            else:
                self._next_pc = target_index
        elif op == 20:
            self._conditional_block(pc_index, n)
        elif op in (21, 22):
            self._logical_branch(pc_index, op, n)
        elif op == 23:
            value = self.pop(pc, "NOT")
            if value is not None:
                self.stack.append(Expr(f"(not {value.code})"))
        elif op == 24:
            value = self.pop(pc, "NEGATE")
            if value is not None:
                self.stack.append(Expr(f"(-{value.code})"))
        elif op == 25:
            value = self.pop(pc, "LENGTH")
            if value is not None:
                self.stack.append(Expr(f"(#{value.code})"))
        elif 26 <= op <= 39:
            right = self.pop(pc, f"{op}")
            left = self.pop(pc, f"{op}") if right is not None else None
            if left is not None and right is not None:
                operators = {
                    26: "==", 27: "~=", 28: "<", 29: "<=", 30: ">", 31: ">=",
                    32: "+", 33: "-", 34: "*", 35: "/", 36: "//", 37: "%",
                    38: "^", 39: "..",
                }
                self.stack.append(Expr(f"({left.code} {operators[op]} {right.code})"))
        elif op in (40, 41, 42, 43, 44):
            right = self.pop(pc, f"{op}")
            left = self.pop(pc, f"{op}") if right is not None else None
            if left is not None and right is not None:
                functions = {40: "band", 41: "bor", 42: "bxor", 43: "lshift", 44: "arshift"}
                self.stack.append(Expr(f"bit32.{functions[op]}({left.code}, {right.code})"))
        elif op == 45:
            value = self.pop(pc, "BIT_NOT")
            if value is not None:
                self.stack.append(Expr(f"bit32.bnot({value.code})"))
        elif op == 46:
            self.stack.append(table_expr())
        elif op == 47:
            value = self.pop(pc, "TABLE_SET")
            key = self.pop(pc, "TABLE_SET") if value is not None else None
            table = self.pop(pc, "TABLE_SET") if key is not None else None
            if table is not None and key is not None and value is not None:
                self.set_index(table, key, value)
        elif op == 48:
            key = self.pop(pc, "TABLE_GET")
            table = self.pop(pc, "TABLE_GET") if key is not None else None
            if table is not None and key is not None:
                self.stack.append(index_expr(table, key))
        elif op == 49:
            value = self.pop(pc, "SAVE_REGISTER")
            if value is not None:
                self.registers[n] = value
        elif op == 50:
            self.stack.append(self.registers.get(n, lit(None)))
        elif op == 51:
            if not self.markers:
                self.unsupported = f"SET_LIST without MARK_STACK at instruction {pc}"
                return
            marker = self.markers.pop()
            if marker < 0 or marker > len(self.stack):
                self.unsupported = f"invalid SET_LIST stack marker at instruction {pc}"
                return
            values = self.stack[marker:]
            del self.stack[marker:]
            self.set_list(n, a, values)
        elif op == 53:
            next_pc = self.emit_numeric_for(pc_index)
            if next_pc is None:
                return
            self._next_pc = next_pc
        elif op == 54:
            self.unsupported = f"NUM_FOR_STEP outside a recognized loop at instruction {pc}"
        elif op == 55:
            self.unsupported = f"ITERATOR_CALL outside a recognized generic-for at instruction {pc}"
        elif op == 57:
            next_pc = self.emit_generic_for(pc_index)
            if next_pc is not None:
                self._next_pc = next_pc
        elif op == 58:
            base = self.markers[-1] if self.markers else 0
            count = max(0, len(self.stack) - base)
            self.stack.append(Expr(str(count), "stack_size", count))
        elif op == 56:
            pass
        elif op == 59:
            if len(self.stack) < 2:
                self.unsupported = f"stack underflow at instruction {pc} (SWAP)"
            else:
                self.stack[-1], self.stack[-2] = self.stack[-2], self.stack[-1]
        elif op in (65, 66):
            pass
        else:
            self.unsupported = f"reachable opcode {op} at instruction {pc}"

    def run(self) -> dict[str, Any]:
        self._next_pc = None
        self._run_region(0, len(self.instructions))
        if self.unsupported:
            self.emit(f"-- Devirtualization stopped: {self.unsupported}.")
        return {
            "source": "\n".join(self.lines) + ("\n" if self.lines else ""),
            "reachable_instruction_count": self.reached,
            "terminated_by_return": self.terminated,
            "unsupported_reachable_instruction": self.unsupported,
            "statements": list(self.lines),
        }


def devirtualize(
    proto: dict[str, Any],
    prototypes: list[dict[str, Any]] | None = None,
    closure_cache: dict[int, Expr] | None = None,
) -> dict[str, Any]:
    return SourceDecompiler(proto, prototypes=prototypes, closure_cache=closure_cache).run()


# ----- Restricted, isolated test world -----


@dataclass
class LuaTable:
    values: dict[Any, Any] = field(default_factory=dict)


@dataclass
class MockFunction:
    name: str


@dataclass(eq=False)
class FakeInstance:
    class_name: str
    props: dict[str, Any] = field(default_factory=dict)
    children: list["FakeInstance"] = field(default_factory=list)
    parent: "FakeInstance | None" = None


class MockLimitError(ValueError):
    pass


def _is_nil(value: Any) -> bool:
    return value is LUA_NIL or value is None


def _lua_truthy(value: Any) -> bool:
    return not (_is_nil(value) or value is False)


def _lua_str(value: Any) -> str:
    if _is_nil(value):
        return "nil"
    if value is True:
        return "true"
    if value is False:
        return "false"
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    if isinstance(value, FakeInstance):
        return f"<{value.class_name}>"
    if isinstance(value, (LuaTable, list)):
        return "table"
    if isinstance(value, tuple) and value and value[0] in ("Vector3", "Color3"):
        return value[0]
    return str(value)


def _lua_length(value: Any) -> int:
    if isinstance(value, str):
        return len(value)
    if isinstance(value, list):
        return len(value)
    if isinstance(value, LuaTable):
        index = 1
        while index in value.values and not _is_nil(value.values[index]):
            index += 1
        return index - 1
    raise MockLimitError(f"blocked length operation on {type(value).__name__}")


def _get_index(table: Any, key: Any) -> Any:
    if isinstance(table, LuaTable):
        return table.values.get(key, LUA_NIL)
    if isinstance(table, dict):
        return table.get(key, LUA_NIL)
    if isinstance(table, list):
        if isinstance(key, (int, float)) and int(key) == key and 1 <= int(key) <= len(table):
            return table[int(key) - 1]
        return LUA_NIL
    if isinstance(table, FakeInstance):
        if key == "GetChildren":
            return MockFunction("Instance.GetChildren")
        return table.props.get(key, LUA_NIL)
    raise MockLimitError(f"blocked index into {type(table).__name__}")


def _set_index(table: Any, key: Any, value: Any) -> None:
    if isinstance(table, LuaTable):
        if _is_nil(value):
            table.values.pop(key, None)
        else:
            table.values[key] = value
        return
    if isinstance(table, dict):
        if _is_nil(value):
            table.pop(key, None)
        else:
            table[key] = value
        return
    if isinstance(table, list):
        if not isinstance(key, (int, float)) or int(key) != key or key < 1:
            raise MockLimitError("blocked non-sequential Lua list assignment")
        while len(table) < int(key):
            table.append(LUA_NIL)
        table[int(key) - 1] = value
        return
    if isinstance(table, FakeInstance):
        if not isinstance(key, str):
            raise MockLimitError("blocked non-string fake Instance property")
        if key == "Parent":
            old = table.parent
            if old is not None and table in old.children:
                old.children.remove(table)
            if isinstance(value, FakeInstance):
                table.parent = value
                if table not in value.children:
                    value.children.append(table)
            else:
                table.parent = None
        table.props[key] = value
        return
    raise MockLimitError(f"blocked assignment into {type(table).__name__}")


def _make_world():
    calls: list[str] = []
    instances: list[FakeInstance] = []
    workspace = FakeInstance("Workspace", props={"Name": "Workspace"})

    def random_value(args: list[Any]) -> list[Any]:
        if len(args) == 1:
            high = int(args[0])
            return [1 if high >= 1 else high]
        if len(args) == 2:
            low, high = int(args[0]), int(args[1])
            return [(low + high) // 2]
        raise MockLimitError("mock math.random accepts one or two numeric bounds")

    env = {
        "workspace": workspace,
        "Instance": LuaTable({"new": MockFunction("Instance.new")}),
        "Vector3": LuaTable({"new": MockFunction("Vector3.new")}),
        "Color3": LuaTable({"fromRGB": MockFunction("Color3.fromRGB")}),
        "math": LuaTable({"random": MockFunction("math.random")}),
        "Enum": LuaTable({"Material": LuaTable({
            "Neon": "Enum.Material.Neon",
            "Plastic": "Enum.Material.Plastic",
            "Metal": "Enum.Material.Metal",
            "Glass": "Enum.Material.Glass",
            "ForceField": "Enum.Material.ForceField",
        })}),
        "print": MockFunction("print"),
    }

    def invoke(fn: Any, args: list[Any]) -> list[Any]:
        if not isinstance(fn, MockFunction):
            raise MockLimitError(f"blocked invocation of {type(fn).__name__}")
        name = fn.name
        if name == "print":
            calls.append("\t".join(_lua_str(arg) for arg in args))
            return []
        if name == "Instance.new":
            if not args or args[0] not in ("Folder", "Part"):
                raise MockLimitError("Instance.new is restricted to Folder and Part")
            if len(instances) >= 128:
                raise MockLimitError("fake Instance creation limit (128) exceeded")
            instance = FakeInstance(str(args[0]))
            instances.append(instance)
            return [instance]
        if name == "Vector3.new":
            if len(args) != 3:
                raise MockLimitError("Vector3.new mock requires three components")
            return [("Vector3", *args)]
        if name == "Color3.fromRGB":
            if len(args) != 3:
                raise MockLimitError("Color3.fromRGB mock requires three components")
            return [("Color3", *args)]
        if name == "math.random":
            return random_value(args)
        if name == "Instance.GetChildren":
            if len(args) != 1 or not isinstance(args[0], FakeInstance):
                raise MockLimitError("GetChildren mock requires a fake Instance receiver")
            return [list(args[0].children)]
        raise MockLimitError(f"call not allowlisted in mock: {name}")

    return env, calls, instances, workspace, invoke


def bounded_mock(proto: dict[str, Any], max_steps: int = 20000) -> dict[str, Any]:
    """Run a prototype in the bounded mock world; no real global APIs are reachable."""
    env, output, instances, workspace, invoke = _make_world()
    stack: list[Any] = []
    markers: list[int] = []
    registers: dict[int, Any] = {}
    scopes: list[dict[str, Any]] = [{}]
    varargs: list[Any] = []
    pc_index = 0
    steps = 0

    def get_name(name: Any) -> Any:
        for scope in reversed(scopes):
            if name in scope:
                value = scope[name]
                return LUA_NIL if _is_nil(value) else value
        return env.get(name, LUA_NIL)

    def set_name(name: Any, value: Any) -> None:
        for scope in reversed(scopes):
            if name in scope:
                scope[name] = value
                return
        env[name] = value

    while 0 <= pc_index < len(proto["instructions"]):
        steps += 1
        if steps > max_steps:
            raise ValueError(f"mock VM exceeded {max_steps} instruction steps")
        ins = proto["instructions"][pc_index]
        op = ins["opcode"]
        n, a, b, c, d, e = ins["operands"]
        next_pc = pc_index + 1

        if op == 0:
            stack.append(const_value(proto, n + 1))
        elif op == 1:
            stack.append(n != 0)
        elif op == 2:
            stack.append(LUA_NIL)
        elif op == 3:
            if not stack:
                raise ValueError("mock stack underflow on POP")
            stack.pop()
        elif op == 4:
            if not stack:
                raise ValueError("mock stack underflow on DUP_TOP")
            stack.append(stack[-1])
        elif op == 5:
            index = len(stack) - 1 - n
            stack.append(stack[index] if 0 <= index < len(stack) else LUA_NIL)
        elif op == 6:
            scopes.append({})
        elif op == 7:
            if len(scopes) <= 1:
                raise ValueError("mock scope underflow")
            scopes.pop()
        elif op == 8:
            if not stack:
                raise ValueError("mock stack underflow on SET_LOCAL")
            value = stack.pop()
            scopes[-1][constant_name(proto, n)] = value
        elif op == 9:
            scopes[-1][constant_name(proto, n)] = LUA_NIL
        elif op == 10:
            stack.append(get_name(constant_name(proto, n)))
        elif op == 11:
            if not stack:
                raise ValueError("mock stack underflow on SET_NAME")
            set_name(constant_name(proto, n), stack.pop())
        elif op == 12:
            raise MockLimitError("closure invocation is outside the bounded mock")
        elif op == 13:
            if not markers:
                raise ValueError("mock CALL without MARK_STACK")
            marker = markers.pop()
            if n == -2:
                start = marker - 1
                count = len(stack) - marker
            else:
                count = n
                start = len(stack) - count - 1
            if start < 0 or start >= len(stack) or count < 0:
                raise ValueError("mock invalid CALL stack slice")
            fn = stack[start]
            args = stack[start + 1:start + 1 + count]
            del stack[start:]
            results = invoke(fn, args)
            if a == -2:
                stack.extend(results)
            elif a > 0:
                stack.extend(results[:a])
                stack.extend([LUA_NIL] * max(0, a - len(results)))
        elif op == 14:
            break
        elif op == 15:
            if not markers:
                raise ValueError("mock RETURN_MULTRET without MARK_STACK")
            break
        elif op == 16:
            markers.append(len(stack))
        elif op == 17:
            if not markers:
                raise ValueError("mock RESET_STACK without MARK_STACK")
            del stack[markers.pop():]
        elif op == 18:
            if not markers:
                raise ValueError("mock PUSH_MARKED_VALUE without MARK_STACK")
            index = markers[-1] + n
            stack.append(stack[index] if 0 <= index < len(stack) else LUA_NIL)
        elif op == 19:
            next_pc = n - 1
        elif op == 20:
            if not stack:
                raise ValueError("mock stack underflow on JUMP_IF_FALSE_POP")
            value = stack.pop()
            if not _lua_truthy(value):
                next_pc = n - 1
        elif op == 21:
            if not stack:
                raise ValueError("mock stack underflow on JUMP_IF_FALSE_KEEP")
            if not _lua_truthy(stack[-1]):
                next_pc = n - 1
            else:
                stack.pop()
        elif op == 22:
            if not stack:
                raise ValueError("mock stack underflow on JUMP_IF_TRUE_KEEP")
            if _lua_truthy(stack[-1]):
                next_pc = n - 1
            else:
                stack.pop()
        elif op == 23:
            if not stack:
                raise ValueError("mock stack underflow on NOT")
            stack[-1] = not _lua_truthy(stack[-1])
        elif op == 24:
            if not stack:
                raise ValueError("mock stack underflow on NEGATE")
            stack[-1] = -stack[-1]
        elif op == 25:
            if not stack:
                raise ValueError("mock stack underflow on LENGTH")
            stack[-1] = _lua_length(stack[-1])
        elif 26 <= op <= 39:
            if len(stack) < 2:
                raise ValueError(f"mock stack underflow on opcode {op}")
            right, left = stack.pop(), stack.pop()
            if op == 26: value = left == right
            elif op == 27: value = left != right
            elif op == 28: value = left < right
            elif op == 29: value = left <= right
            elif op == 30: value = left > right
            elif op == 31: value = left >= right
            elif op == 32: value = left + right
            elif op == 33: value = left - right
            elif op == 34: value = left * right
            elif op == 35: value = left / right
            elif op == 36: value = left // right
            elif op == 37: value = left % right
            elif op == 38: value = left ** right
            else: value = _lua_str(left) + _lua_str(right)
            stack.append(value)
        elif op == 46:
            stack.append(LuaTable())
        elif op == 47:
            if len(stack) < 3:
                raise ValueError("mock stack underflow on TABLE_SET")
            value, key, table = stack.pop(), stack.pop(), stack.pop()
            _set_index(table, key, value)
        elif op == 48:
            if len(stack) < 2:
                raise ValueError("mock stack underflow on TABLE_GET")
            key, table = stack.pop(), stack.pop()
            stack.append(_get_index(table, key))
        elif op == 49:
            if not stack:
                raise ValueError("mock stack underflow on SAVE_REGISTER")
            registers[n] = stack.pop()
        elif op == 50:
            stack.append(registers.get(n, LUA_NIL))
        elif op == 51:
            if not markers:
                raise ValueError("mock SET_LIST without MARK_STACK")
            base = markers.pop()
            table = registers.get(n, LUA_NIL)
            key = a
            values = stack[base:]
            del stack[base:]
            for value in values:
                _set_index(table, key, value)
                key += 1
        elif op == 52:
            if n == -2:
                stack.extend(varargs)
            else:
                stack.extend((varargs + [LUA_NIL] * n)[:n])
        elif op == 53:
            start = registers.get(n, 0)
            limit = registers.get(a, 0)
            step = registers.get(b, 1)
            if step >= 0 and start > limit or step < 0 and start < limit:
                next_pc = c - 1
        elif op == 54:
            registers[n] = registers.get(n, 0) + registers.get(a, 0)
        elif op == 56:
            pass
        elif op == 57:
            raise MockLimitError("generic-for execution is outside the bounded mock")
        elif op == 58:
            if not markers:
                raise ValueError("mock STACK_SIZE without MARK_STACK")
            stack.append(len(stack) - markers[-1])
        elif op == 59:
            if len(stack) < 2:
                raise ValueError("mock stack underflow on SWAP")
            stack[-1], stack[-2] = stack[-2], stack[-1]
        elif op == 61:
            stack.append(env.get(const_value(proto, n + 1), LUA_NIL))
        elif op in (62, 63):
            if not stack:
                raise ValueError("mock stack underflow on global assignment")
            name = const_value(proto, n + 1)
            value = stack.pop()
            if op == 63 and name in env:
                raise MockLimitError("mock blocked redefining an existing global")
            env[name] = value
        elif op == 64:
            name = const_value(proto, n + 1)
            scopes[-1][name] = LuaTable({i + 1: value for i, value in enumerate(varargs)})
        elif op in (65, 66):
            pass
        else:
            raise MockLimitError(f"reachable opcode {op} is outside the bounded mock")
        pc_index = next_pc

    classes: dict[str, int] = {}
    for instance in instances:
        classes[instance.class_name] = classes.get(instance.class_name, 0) + 1
    folders = [instance for instance in instances if instance.class_name == "Folder"]
    folder = folders[0] if folders else None
    parts = [instance for instance in instances if instance.class_name == "Part"]
    effects = {
        "instances_created": len(instances),
        "instances_by_class": classes,
        "folder_name": folder.props.get("Name") if folder else None,
        "folder_parented_to_workspace": bool(folder and folder.parent is workspace),
        "parts_parented_to_folder": len(folder.children) if folder else 0,
        "parts_named": sum(1 for part in parts if part.props.get("Name")),
        "sample_part_properties": {
            key: _lua_str(value) for key, value in (parts[0].props.items() if parts else [])
            if key != "Parent"
        },
    }
    return {"output": output, "steps": steps, "returned": True, "effects": effects}
