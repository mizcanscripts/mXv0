# POTATOHOOK-style static deobfuscator

This tool statically unwraps the four supplied POTATOHOOK-style files, decodes their embedded SwiftNoob payloads, reconstructs reachable Lua source, and (optionally) verifies behavior in a restricted mock. It never calls `loadstring`/`load` and never runs the supplied Lua.

## Run

From the project root after extracting the archive:

```bash
python3 Potatohook/deobfuscator.py \
  --out-dir Potatohook/output \
  Potatohook/samples/'sample_obf.lua (1).txt' \
  Potatohook/samples/'script_obf.lua (6).txt' \
  Potatohook/samples/'script_obf.lua (7).txt' \
  Potatohook/samples/'script_obf.lua (8).txt'
```

For each file the tool writes:

- `*_inner_swiftnoob.lua` — custom-base85-decoded inner layer;
- `*_recovered.lua` — normalized source reconstructed from reachable VM instructions;
- `*_payload.bin` — checksum-validated inner bytecode payload;
- `*_analysis.json` — outer-layer metadata, constants, full VM disassembly, source result, and mock summary.

Run regression tests with:

```bash
python3 -m unittest -v Potatohook.test_deobfuscator
```

The archive includes the parser and the SwiftNoob VM decoder required by this tool; it has no pip dependencies and can run offline with Python 3.

## Vendored layout

The dependency folders mirror the current repository naming under [`src/deobfuscators`](https://github.com/mizcanscripts/mXv0/tree/main/src/deobfuscators): `Prometheus Rust` provides the `prom_deobf` Lua parser, and `Swiftnoob` provides the nested VM decoder. The sibling `Prometheus` directory is a separate deobfuscator and is not required by this PotatoHook tool. The vendored parser and SwiftNoob decoder files were checked against the corresponding current GitHub files; their blob hashes match, except for the Swiftnoob parser-path adjustment needed for this bundled layout. The Prometheus Rust license and third-party VM-template notice are included.

## Coverage and safety

- Dynamically extracts each sample's own unique 85-character base85 alphabet from the Lua AST; no alphabet is hard-coded.
- Decodes the `e` field, parses the resulting inner Lua without evaluating it, then validates and decodes the nested SwiftNoob payload.
- Uses the current source reconstructor for locals, table/property operations, calls, and the numeric `for` pattern in the large sample.
- Its bounded behavior check only uses a synthetic `print` and, for the PartStorm sample, fake `Folder`/`Part`, `Vector3`, `Color3`, `math.random`, `Enum.Material`, `workspace`, and `GetChildren`. The mock has strict step/object caps and no live game/network/filesystem APIs.

Hard/xhard SwiftNoob headers, general conditional-flow structuring, generic-for loops, and arbitrary closures remain unsupported; reachable unknown instructions stop with a diagnostic.
