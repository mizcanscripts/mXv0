# Luraph v14.9 deobfuscator

A standalone, version-pinned entrypoint for the Luraph v14.9 engine. The shared
Python lifter/runtime support and the required Luau assets are included under
`_engine/`; it does not import from the sibling `mXv0-deobf-bot` checkout.

## Run

From the repository root:

```bash
python3 src/deobfuscators/Luraph/v14.9/deobfuscator.py input.lua -o output.lua
```

Useful options include `--debug` (keep intermediate files), `--no-devirt` (emit
a behavior trace only), and `--trace-fallback` (allow a behavior trace when
lifting and loadstring recovery do not produce source). Run `--help` for the
full option list. Without `-o`, the CLI writes its default result beside the
input file.

Run the bundled runtime smoke test from this folder with:

```bash
python3 -m unittest -v test_deobfuscator
```

## Requirements and runtime

- Python 3.10 or newer; no third-party Python packages are required.
- Linux x86_64 and AArch64/ARM64 Luau and Luau AST runtimes are bundled in
  `_engine/bin/`. If an archive strips executable bits, restore them with:

  ```bash
  chmod +x src/deobfuscators/Luraph/v14.9/_engine/bin/luau* \
    src/deobfuscators/Luraph/v14.9/_engine/bin/luau-ast*
  ```

- On Windows, the shared harness can obtain the Luau executables on first use;
  that path requires network access. Other platforms need a compatible Luau
  runtime and AST executable installed in `_engine/bin/`.

The tool runs the input in a local, fake Roblox/executor environment to observe
VM behavior and answer selected constant requests. That is not an OS security
sandbox; only analyze inputs you trust. Runtime-observed paths can be partial,
and unsupported or unobserved code may remain incomplete. `--trace-fallback`
returns a behavior trace, not reconstructed original source.

## Bundle provenance

`_engine/` contains the v14.9 engine and shared support modules vendored from
the workspace's `mXv0-deobf-bot/deobf_engine` tree. Keep source headers and any
component-level notices intact when modifying or redistributing the bundle.
The parent repository does not declare one blanket license for every bundled
component; follow the applicable notice/license for each component.
