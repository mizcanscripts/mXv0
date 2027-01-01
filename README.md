<div align="center">

<a href="https://discord.gg/nAVrm7z7DE"><img src="assets/banner.png" alt="mXv0 Deobfuscator Src, by Mizumaru" width="100%"></a>

<p>
<a href="https://discord.gg/nAVrm7z7DE"><img src="assets/badges/badge-server.svg" alt="server: .gg/nAVrm7z7DE"></a>
<img src="assets/badges/badge-ogs-author.svg" alt="made by Mizumaru">
<img src="assets/badges/badge-discord-user.svg" alt="discord: r37q">
<img src="assets/badges/badge-language-py.svg" alt="language: Python">
<img src="assets/badges/badge-scripts.svg" alt="scripts: Lua/Luau">
<img src="assets/badges/badge-lines.svg" alt="code lines: 0">
<img src="assets/badges/badge-platform.svg" alt="platform: Linux x86_64">
</p>

### mXv0 tools to make supported Lua and Luau scripts more readable

<img src="assets/icons/globe.svg" width="16" height="16" align="top" alt=""> [**mXv0**](https://discord.gg/nAVrm7z7DE) &emsp; <img src="assets/icons/download.svg" width="16" height="16" align="top" alt=""> [**Download**](https://github.com/mizcanscripts/mXv0) &emsp; <img src="assets/icons/bolt.svg" width="16" height="16" align="top" alt=""> [**Quick start**](#quick-start)

</div>

<img src="assets/uwu-divider-iguess.png" alt="" width="100%">

<a name="what-is-it"></a>

## <img src="assets/icons/info.svg" width="24" height="24" align="top" alt="">&nbsp; What is it?

**mXv0 Deobfuscator Source** is a collection of source tools for analyzing and simplifying supported Lua and Luau scripts. It includes the normal Prometheus deobfuscation pipeline, the Prometheus Rust source deobfuscator and VM devirtualizer/decompiler, and a local environment logger.

The Prometheus Rust tool automatically applies recognized source transforms and VM recovery; you do not choose a preset before running it. Its preset report is heuristic because the preset name is usually not embedded, and some presets can produce indistinguishable output. Neither deobfuscator executes the submitted script. Review recovered code; syntax validity is not a proof of runtime equivalence.

The environment logger records only behavior reached during its bounded simulation; it does not recover the original source or use a live Roblox account or game server.

The project uses Python, JavaScript, Lua/Luau, and C/C++. Platform support varies by tool. The native environment logger has been built and smoke-tested on Linux x86_64; Android ARM64 is an intended target but has not been verified.

<a name="obfuscators"></a>

## <img src="assets/icons/unlock.svg" width="24" height="24" align="top" alt="">&nbsp; Included deobfuscators

This source bundle includes two Prometheus-focused tools:

| Tool | What it does |
|---|---|
| **Prometheus** | Applies the included source-to-source deobfuscation pipeline to supported Prometheus-style Lua scripts. Unsupported variants or syntax may remain unrecovered. |
| **Prometheus Rust** | Reverses recognized source layers, decodes supported VM bytecode, and devirtualizes/decompiles functions to Lua/Luau. It is algorithmic static analysis—not hardcoded sample output—and does not execute the input. Preset candidates are reported heuristically; an exact preset may be unknowable from the output. |

No separate loader deobfuscators are included in this source bundle. Network-dependent loader stages may remain unresolved; no compatibility is guaranteed for other obfuscators or loaders.

<a name="see-it-work"></a>

## <img src="assets/icons/eye.svg" width="24" height="24" align="top" alt="">&nbsp; See it work

<div align="center">
<img src="assets/preview.png" alt="The preview of mXv0 Prometheus deobfuscator running its example script" width="100%">
</div>

## Input:

```lua
-- PrometheusRust
-- preset: Weak
local n = 10 + 20
print(n)
```

<a name="quick-start"></a>

## <img src="assets/icons/bolt.svg" width="24" height="24" align="top" alt="">&nbsp; Quick start

1. Download this repository using **Code → Download ZIP**, then extract it.
2. Install **Node.js 18 or newer** for Prometheus and **Python 3.8 or newer** for Prometheus Rust.
3. From the extracted repository root, run either tool. The paths below match the current `src/deobfuscators/` layout; quote `Prometheus Rust` because the directory name contains a space.

```sh
node src/deobfuscators/Prometheus/bin/pdeobf.js --help
node src/deobfuscators/Prometheus/bin/pdeobf.js input.lua -o output.lua

python3 "src/deobfuscators/Prometheus Rust/deobf.py" --help
python3 "src/deobfuscators/Prometheus Rust/deobf.py" input.lua -o output.lua
```

Optional VM disassembly and profile tests:

```sh
python3 "src/deobfuscators/Prometheus Rust/deobf.py" input.lua -o output.lua --disasm vm.txt
(cd "src/deobfuscators/Prometheus Rust" && python3 tests/check_samples.py && python3 tests/test_profiles.py)
(cd src/deobfuscators/Prometheus && npm test)
```

The Prometheus Rust CLI prints a preset profile and candidate list automatically. For example, it may report **Medium/Strong** rather than claim one exact preset when the input contains no decisive label. No `npm install`, `pip install`, or Rust compiler is required for these two deobfuscators.

If you find the project useful, please star the repository and join the **mXv0 Discord**: https://discord.gg/nAVrm7z7DE

When reusing the source, preserve each folder’s `LICENSE` and any required third-party notices, and credit mXv0 for its specific integrations. Misuse of material or rights controlled by Mizumaru may result in a takedown request, including a DMCA notice where legally applicable. This does not override the bundled MIT license or third-party rights.

<img src="assets/uwu-divider-iguess.png" alt="" width="100%">

<div align="center">

<img src="assets/mizumaru-pfp.png" alt="Mizumaru" width="150">

## Made by Mizumaru †

<img src="assets/icons/globe.svg" width="16" height="16" align="top" alt=""> [mzx-wtf](https://mzx-wtf.cc.cd/main) &emsp; <img src="assets/icons/chat.svg" width="16" height="16" align="top" alt=""> Discord: `r37q`

<sub>Not affiliated with Roblox.</sub>

</div>
