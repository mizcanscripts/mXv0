"""Conservative preset-profile hints for Prometheus Rust outputs.

The obfuscator generally does not embed its selected preset. Several presets
can emit the same observable layers (the included Cff/Vmify examples are byte
for byte identical), so this module reports candidate families rather than
claiming an exact preset from a heuristic.
"""
import re

_PRESET_TAG = re.compile(
    r"(?im)^\s*--[^\n]*?\b(?:preset|strength)\s*[:=]\s*\[?\s*"
    r"(Minify|Weak|Cff|Vmify|Medium|Strong)\b"
)


def classify_preset(source, result):
    """Return a conservative preset/profile report from source and a Result.

    `preset` is populated only when an explicit supported preset tag appears in
    a Lua comment. Otherwise `candidates` and `profile` describe the layers
    recovered by the deobfuscator; they are not an exact preset determination.
    """
    match = _PRESET_TAG.search(source[:8192])
    if match:
        preset = match.group(1)
        return {
            "preset": preset,
            "candidates": [preset],
            "profile": "explicit preset tag",
            "method": "explicit metadata",
            "exact": True,
            "evidence": ["preset label found in a source comment"],
        }

    steps = [str(step).lower() for step in getattr(result, "steps", [])]
    disassembly = getattr(result, "disassembly", [])
    has_vm = bool(disassembly) or any("devirtualized" in step for step in steps)
    flags = {
        "numbers": any("number expressions" in step for step in steps),
        "dispatcher": any("dispatcher loops" in step for step in steps),
        "array": any("constant array" in step for step in steps),
        "strings": any("decrypted" in step and "strings" in step for step in steps),
        "anti_tamper": any("anti-tamper" in step for step in steps),
        "generic_for": any("generic for loops" in step for step in steps),
    }
    evidence = []
    if has_vm:
        evidence.append("register VM decoded/devirtualized")
    if flags["numbers"]:
        evidence.append("number-expression layer recovered")
    if flags["dispatcher"]:
        evidence.append("flattened dispatcher layer recovered")
    if flags["array"]:
        evidence.append("constant-array layer recovered")
    if flags["strings"]:
        evidence.append("encrypted-string layer recovered")
    if flags["anti_tamper"]:
        evidence.append("anti-tamper layer removed")
    if flags["generic_for"]:
        evidence.append("generic-for wrapper recovered")

    layered = all(flags[key] for key in ("numbers", "dispatcher", "array", "strings", "anti_tamper"))
    if layered and has_vm:
        profile = "layered VM profile; Medium/Strong candidates"
        candidates = ["Medium", "Strong"]
        confidence = "family-level"
    elif has_vm and flags["dispatcher"] and flags["array"] and not any(
        flags[key] for key in ("numbers", "strings", "anti_tamper")
    ):
        profile = "Weak-like VM profile; custom step orders may look the same"
        candidates = ["Weak", "custom step order"]
        confidence = "heuristic"
    elif has_vm and not any(flags.values()):
        profile = "VM-only profile; Cff and Vmify are indistinguishable here"
        candidates = ["Cff", "Vmify"]
        confidence = "family-level"
    elif not steps and not has_vm:
        profile = "no reversible source/VM layers detected; Minify, plain Lua, or unsupported variant"
        candidates = ["Minify", "plain/unrecognized Lua"]
        confidence = "low"
    else:
        profile = "mixed/custom or partially recognized layer profile"
        candidates = []
        confidence = "low"

    if not evidence:
        evidence.append("no known transform or VM marker was recovered")
    if getattr(result, "warnings", []):
        confidence = "low"
        evidence.append("deobfuscator emitted warnings; profile is less reliable")

    return {
        "preset": None,
        "candidates": candidates,
        "profile": profile,
        "method": "heuristic layer profile",
        "confidence": confidence,
        "exact": False,
        "evidence": evidence,
        "note": "Prometheus-Rust usually does not encode an exact preset label; candidates can overlap.",
    }
