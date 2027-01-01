# Prometheus Deobfuscator Source

This folder contains the normal Prometheus-style Lua deobfuscator (`pdeobf`). The Prometheus Rust deobfuscator is kept separately in the sibling `../Prometheus Rust/` directory.

## Use

Requires Node.js 18 or newer. No external npm packages are required.

```sh
node bin/pdeobf.js input.lua -o output.lua
node bin/pdeobf.js input.lua --force -o output.lua
```

Run the project tests with `npm test` from this folder.

The CLI parses source and applies its included transformation pipeline. It reparses generated output before returning it; if validation fails, it reports the issue and preserves the original input. This checks syntax against the bundled parser, not equivalence under every Lua/Luau runtime. The tool does not execute submitted scripts. Unsupported variants or syntax may remain unrecovered; review output before use.

## Reuse and license

See [`LICENSE`](LICENSE) for the applicable MIT terms and preserve its notice when redistributing. The separate Rust project has its own license and third-party notice.
