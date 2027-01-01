# Prometheus-Rust Deobfuscator

Source-layer deobfuscator and register-VM devirtualizer/decompiler for Lua/Luau protected by [Prometheus-Rust](https://github.com/prostone4/Prometheus-Rust).

This implementation is **static and algorithmic**: it parses the input, reverses recognized source transforms, identifies supported VM handlers, decodes bytecode, and emits recovered source. It does not execute the submitted script or return a hardcoded demo result.

## Requirements

- Python 3.8 or newer
- No pip packages required

## CLI

```sh
python3 deobf.py input.lua -o recovered.lua
```

Useful options:

```sh
python3 deobf.py input.lua -o recovered.lua --disasm vm.txt
python3 deobf.py input.lua -o recovered.lua --no-devirt
python3 deobf.py input.lua -o recovered.lua --keep-names
```

Without `-o`, the CLI writes to `output/<input-name>.deobf.<extension>`.

## Library

```python
from pathlib import Path
from prom_deobf import deobfuscate

text = Path("input.lua").read_bytes().decode("latin-1")
result = deobfuscate(text)
print(result.source)
print(result.steps)
print(result.warnings)
```

## Supported samples and tests

The included sample set covers Minify, Weak, Cff, Vmify, Medium, Strong, and Luau Strong output. Run the checked-in sample comparisons with:

```sh
python3 tests/check_samples.py
```

The parser and VM templates target the Prometheus-Rust version represented by the included samples. A changed VM layout may need new handler templates. Local names/comments removed by the obfuscator cannot be restored exactly. Syntax validation is not a formal runtime-equivalence proof; review results before use.

## Source layout

- `deobf.py` — command-line interface
- `prom_deobf/` — parser, source passes, VM decoder, decompiler, and printer
- `samples/`, `output/` — test inputs and expected results
- `tests/` — sample checks and optional obfuscator/runtime-driven suites
- `third_party/PROMETHEUS-RS-LICENSE` — license for the VM templates

## Credits and license

MIT; see [`LICENSE`](LICENSE). VM templates derived from Prometheus-Rust retain their separate notice in [`third_party/PROMETHEUS-RS-LICENSE`](third_party/PROMETHEUS-RS-LICENSE). Preserve both notices when redistributing.
