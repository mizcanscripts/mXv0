<div align="center">

<a href="https://discord.gg/nAVrm7z7DE"><img src="assets/banner.png" alt="mXv0 Deobfuscator Src, by Mizumaru" width="100%"></a>

<p>
<a href="[https://leakd.fr](https://discord.gg/nAVrm7z7DE)"><img src="assets/badges/badge-server.svg" alt="server: .gg/nAVrm7z7DE"></a>
<img src="assets/badges/badge-ogs-author.svg" alt="made by Mizumaru">
<img src="assets/badges/badge-discord-user.svg" alt="discord: r37q">
<img src="assets/badges/badge-language-py.svg" alt="language: Python">
<img src="assets/badges/badge-scripts.svg" alt="scripts: Lua/Luau">
<img src="assets/badges/badge-lines.svg" alt="code lines: 0">
<img src="assets/badges/badge-platform.svg" alt="platform: Linux x86_64">
</p>

### mXv0 best-effort tools to make supported Lua and Luau scripts more readable

<img src="assets/icons/globe.svg" width="16" height="16" align="top" alt=""> [**leakd.fr**](https://leakd.fr) &emsp; <img src="assets/icons/download.svg" width="16" height="16" align="top" alt=""> [**Download**](https://github.com/prostone4/LeakD-EnvLogger/releases/latest) &emsp; <img src="assets/icons/bolt.svg" width="16" height="16" align="top" alt=""> [**Quick start**](#quick-start)

</div>

<img src="assets/uwu-divider-iguess.png" alt="" width="100%">

<a name="what-is-it"></a>

## <img src="assets/icons/info.svg" width="24" height="24" align="top" alt="">&nbsp; What is it?

**mXv0 Deobfuscator Source** is a collection of tools for analyzing and simplifying supported Lua and Luau scripts. It includes deobfuscation pipelines, a best-effort Prometheus-Rust static analyzer, and a local environment logger.

Static analysis can simplify recognizable patterns, but results may be partial and should be reviewed. The environment logger records only behavior reached during its bounded simulation; it does not recover the original source or use a live Roblox account or game server.

The project uses Python, JavaScript, Lua/Luau, and C/C++. Platform support varies by tool. The native environment logger has been built and smoke-tested on Linux x86_64; Android ARM64 is an intended target but has not been verified.


<a name="obfuscators"></a>

## <img src="assets/icons/unlock.svg" width="24" height="24" align="top" alt="">&nbsp; Included deobfuscators

This source bundle currently includes two Prometheus-focused tools:

| Tool | What it does |
|---|---|
| **Prometheus** | Applies the included deobfuscation pipeline to supported Prometheus-style Lua scripts. Results may be partial or unsupported for some variants. |
| **Prometheus-Rust** | Performs best-effort static analysis on Prometheus-Rust-shaped Lua/Luau. It does not run the obfuscator or execute the input, and may leave VM logic or runtime-generated behavior unresolved. |

No separate loader deobfuscators are included in this bundle. Network-dependent loader stages may remain unresolved; no compatibility is guaranteed for other obfuscators or loaders.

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

1. Download this repository from GitHub using **Code → Download ZIP**, then extract it.
2. Install **Node.js 18 or newer**.
3. From the extracted repository folder, run either tool:

```sh
cd Prometheus
node bin/pdeobf.js --help
node bin/pdeobf.js input.lua -o output.lua
```

For the Prometheus-Rust analyzer:

```sh
cd "../Prometheus Rust"
node bin/prometheus-rust.js --help
node bin/prometheus-rust.js input.lua --out output.lua --report analysis.json
node --test test/prometheus-rust.test.js
```

No `npm install` or Rust compiler is required. The Prometheus-Rust tool is best-effort static analysis; review its output.

If you find the project useful, please star the repository and join the **mXv0 Discord**: https://discord.gg/nAVrm7z7DE

When reusing the source, preserve each folder’s `LICENSE` and any required notices, and credit mXv0 for its specific integrations. Misuse of material or rights controlled by Mizumaru may result in a takedown request, including a DMCA notice where legally applicable. This does not override the bundled MIT license or third-party rights.

<img src="assets/uwu-divider-iguess.png" alt="" width="100%">

<div align="center">

<img src="assets/mizumaru-pfp.png" alt="Mizumaru" width="150">

## Made by Mizumaru †

<img src="assets/icons/globe.svg" width="16" height="16" align="top" alt=""> [mzx-wtf](https://mzx-wtf.cc.cd/main) &emsp; <img src="assets/icons/chat.svg" width="16" height="16" align="top" alt=""> Discord: `r37q`

<sub>Not affiliated with Roblox.</sub>

</div>
