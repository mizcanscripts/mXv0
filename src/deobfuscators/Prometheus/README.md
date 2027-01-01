# Prometheus Deobfuscator Source

This folder contains the **normal Prometheus-style Lua deobfuscator** (`pdeobf`). The full Prometheus-Rust deobfuscator is kept in a separate sibling folder, `Prometheus-Rust-Deobfuscator/`.

## Tool and limits

The CLI parses Lua-like source and applies its included transformation pipeline. It is intended for supported Prometheus-style wrappers and variants; detection can be bypassed with `--force`, but that does not make unsupported syntax or every variant recoverable. The final generated text is reparsed with the bundled parser before it is returned. If that check fails, the tool emits a warning and returns the original input unchanged instead of publishing malformed transformed text. This is a syntax check for the bundled parser, not a proof of equivalent behavior or compatibility with every Lua/Luau runtime. Review output for correctness. The tool uses static parsing and analysis only; it does not launch a Roblox client, an external Lua runtime, or execute the submitted script.

Identifier suggestions use conservative, sample-guided cues such as Roblox service names, collection/connection return values, and short string-led payload tables. URLs and long strings are not expanded into enormous variable names; uncertain bindings retain safe generic names rather than receiving a fabricated semantic label.

For efficiency, the string-analysis pass removes only unreferenced local declarations whose initializers have already folded to side-effect-free literals before interpreter simulation. Bindings used by nested closures and any initializer that can call or mutate something are left intact. A detector-positive synthetic 608,064-byte stress fixture completed in 0.54 s after this change (1.26 s before) and its emitted Lua passed the bundled syntax check; this is a targeted benchmark, not a guarantee for every large script.

```sh
node bin/pdeobf.js --help
node bin/pdeobf.js input.lua -o output.lua
node bin/pdeobf.js input.lua --force -o output.lua
npm test
```

## Requirements and platform

- Node.js **18 or newer**. The bundled `package.json` declares no external npm dependencies, so `npm install` is not required.
- This is a JavaScript source package; a Rust or C++ compiler, Python, and Windows executable are not required.
- Verified in the development workspace with Node.js 20.20.2 on Linux x86_64. Windows, macOS, ARM64, and other Node/platform combinations have not been tested here.
- The Discord `.prometheusdeobf` runner rejects inputs larger than 4 MiB, caps Node's old-space heap at 768 MiB, and has a five-minute child-process timeout. The standalone CLI does not currently impose those bot-specific limits.

Run commands from this directory. For the bot's built-in command routing and extra engines, see the parent project's README and requirements; this package alone does not include the Discord bot.

## Reuse, credit, and license

The included [`LICENSE`](LICENSE) is MIT and contains the original copyright and permission notice. Preserve it with copies or substantial portions, and follow its terms. The license and any separate notices control the components they cover; this README does not grant a blanket license to other material.

The mXv0 maintainer may request a takedown for violations involving rights or material the maintainer actually controls, subject to applicable law and third-party rights. This statement does not revoke or narrow compliant use allowed by the included MIT license.

## Community

Join the mXv0 Discord server: <https://discord.gg/nAVrm7z7DE>
