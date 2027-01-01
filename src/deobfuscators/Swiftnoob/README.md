# SwiftNoob static deobfuscator

A syntax-aware decoder and bounded devirtualizer built against the supplied samples. It does **not** execute the obfuscated Lua or contact a Roblox/game environment.

## Run it

After extracting the repository, run these commands from its root. The paths use the current `src/deobfuscators/Swiftnoob` directory name:

```bash
python3 src/deobfuscators/Swiftnoob/deobfuscator.py \
  --out-dir src/deobfuscators/Swiftnoob/output \
  "src/deobfuscators/Swiftnoob/samples/script_obf.lua (1).txt" \
  src/deobfuscators/Swiftnoob/samples/script_obf.lua.txt \
  "src/deobfuscators/Swiftnoob/samples/script_obf.lua (2).txt" \
  "src/deobfuscators/Swiftnoob/samples/script_obf.lua (3).txt" \
  "src/deobfuscators/Swiftnoob/samples/script_obf.lua (4).txt" \
  "src/deobfuscators/Swiftnoob/samples/script_obf.lua (5).txt" \
  src/deobfuscators/Swiftnoob/samples/sample_obf.lua.txt
```

The repository vendors the syntax parser in `src/deobfuscators/Prometheus Rust/prom_deobf`, so the decoder has no pip dependencies and runs offline with Python 3.

For each input it writes:

- `*_recovered.lua` — normalized recovered source for reachable, supported bytecode;
- `*_decoded.json` — decoded constants and the complete prototype instruction listing;
- `*_payload.bin` — decrypted payload, including its four-byte checksum trailer.

Run regression tests from the repository root with:

```bash
(cd src/deobfuscators/Swiftnoob && python3 -m unittest -v test_deobfuscator)
```

## What it currently supports

- Extracts the literal payload, 16-byte seed table, and 256-entry opcode permutation from the Lua AST.
- Reverses the outer rolling XOR stream and validates its rolling 32-bit checksum.
- Parses the supplied default header-1 VM layout, reverses the opcode permutation, and decodes string/number constants.
- Devirtualizes the reachable straight-line subset and the numeric-for pattern used by these samples. It stops at VM returns, so unreachable tail instructions are not emitted as source.
- Reconstructs local assignments, property/index accesses, table literals, calls, arithmetic/string concatenation, numeric loops, and stack-marker temporaries for the supplied default-mode prototypes.
- Runs a separate bounded mock VM. Simple samples get a synthetic `print`; the larger Roblox-flavored sample gets only fake `Instance`/`Folder`/`Part`, `Vector3`, `Color3`, `math.random`, `Enum.Material`, `workspace`, `GetChildren`, and `print` values. There are no real game APIs or external effects.

Hard/xhard headers, general conditional/generic-loop structuring, and arbitrary closures are not implemented. Unsupported reachable bytecode stops with a diagnostic rather than silently producing guessed source.

See [ANALYSIS.md](ANALYSIS.md) for the algorithm, VM notes, and sample results.
