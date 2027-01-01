# SwiftNoob static deobfuscator

A syntax-aware decoder and bounded devirtualizer built against the two supplied samples. It does **not** execute the obfuscated Lua or contact a Roblox/game environment.

## Run it

After extracting the archive, run from its project root:

```bash
python3 swiftnoob_deobfuscator/deobfuscator.py \
  --out-dir swiftnoob_deobfuscator/output \
  samples/'script_obf.lua (1).txt' \
  samples/script_obf.lua.txt \
  samples/'script_obf.lua (2).txt' \
  samples/'script_obf.lua (3).txt' \
  samples/'script_obf.lua (4).txt' \
  samples/'script_obf.lua (5).txt' \
  samples/sample_obf.lua.txt
```

The archive vendors the small syntax parser it needs, so the decoder has no pip dependencies and runs offline with Python 3.

For each input it writes:

- `*_recovered.lua` — normalized recovered source for reachable, supported bytecode;
- `*_decoded.json` — decoded constants and the complete prototype instruction listing;
- `*_payload.bin` — decrypted payload, including its four-byte checksum trailer.

`python3 -m unittest -v swiftnoob_deobfuscator.test_deobfuscator` runs the regression checks.

## What it currently supports

- Extracts the literal payload, 16-byte seed table, and 256-entry opcode permutation from the Lua AST.
- Reverses the outer rolling XOR stream and validates its rolling 32-bit checksum.
- Parses the supplied default header-1 VM layout, reverses the opcode permutation, and decodes string/number constants.
- Devirtualizes the reachable straight-line subset and the numeric-for pattern used by these samples. It stops at VM returns, so unreachable tail instructions are not emitted as source.
- Reconstructs local assignments, property/index accesses, table literals, calls, arithmetic/string concatenation, numeric loops, and stack-marker temporaries for the supplied default-mode prototypes.
- Runs a separate bounded mock VM. Simple samples get a synthetic `print`; the larger Roblox-flavored sample gets only fake `Instance`/`Folder`/`Part`, `Vector3`, `Color3`, `math.random`, `Enum.Material`, `workspace`, `GetChildren`, and `print` values. There are no real game APIs or external effects.

Hard/xhard headers, general conditional/generic-loop structuring, and arbitrary closures are not implemented. Unsupported reachable bytecode stops with a diagnostic rather than silently producing guessed source.

See [ANALYSIS.md](ANALYSIS.md) for the algorithm, VM notes, and sample results.
