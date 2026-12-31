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

## <img src="assets/icons/unlock.svg" width="24" height="24" align="top" alt="">&nbsp; Obfuscators and loaders

## Included deobfuscators

This source bundle currently includes two Prometheus-focused tools:

| Tool | What it does |
|---|---|
| **Prometheus** | Applies the included deobfuscation pipeline to supported Prometheus-style Lua scripts. Results may be partial or unsupported for some variants. |
| **Prometheus-Rust** | Performs best-effort static analysis on Prometheus-Rust-shaped Lua/Luau. It does not run the obfuscator or execute the input, and may leave VM logic or runtime-generated behavior unresolved. |

No separate loader deobfuscators are included in this bundle. Network-dependent loader stages may remain unresolved; no compatibility is guaranteed for other obfuscators or loaders.

<a name="see-it-work"></a>

## <img src="assets/icons/eye.svg" width="24" height="24" align="top" alt="">&nbsp; See it work

<div align="center">
<img src="assets/web.png" alt="The web page of LeakD Env Logger running its example script" width="100%">
</div>

```text
[0.000] START example.luau 1520 bytes, 51 lines
[0.000] CALL identifyexecutor() -> "LeakD", "1.0.0"
[0.000] SET Report.Parent = game.ReplicatedStorage
[0.000] HOOK hookfunction(print, fn) -> print [#1]
[0.000] CONNECT game.Players.PlayerAdded:Connect(fn) -> #2
[0.000] HTTP GET "https://cdn.example/config.lua" via game:HttpGet -> 200 (simulated)
[0.100] LOAD loadstring("return { speed = 24, key = \"sandbox-demo\" }") -> fn
[0.100]   #1 PRINT [loader] speed 24
[0.100] SET workspace.Player.Humanoid.WalkSpeed = 24
[0.100] CALL writefile("loader_cache.txt", "sandbox-demo")
[0.100] CALL setclipboard("https://cdn.example/?user=1")
[1.001]   #3 CALL game.ReplicatedStorage.Report:FireServer("Player", 1, "LeakD 1.0.0")
[41.384] END done
```

<a name="quick-start"></a>

## <img src="assets/icons/bolt.svg" width="24" height="24" align="top" alt="">&nbsp; Quick start

1. Download **`LeakD-EnvLogger-v1.0.0-win64.zip`** from [**Releases**](https://github.com/prostone4/LeakD-EnvLogger/releases/latest).
2. Unzip it anywhere. Nothing to install.
3. Double-click **`Start web page.bat`**, or use the command line from that folder:

```powershell
.\rbxenv script.luau                                   # the log, on screen
.\rbxenv --jsonl run.jsonl script.luau                 # every event, as JSON Lines
.\rbxenv --reconstruct clean.luau script.luau          # a readable script rebuilt from the log
.\rbxenv --place-id 1234 --user-name Prostone script.luau
.\rbxenv fetch 'loadstring(game:HttpGet("https://..."))()'
.\rbxenv fetch --key YOUR-KEY https://api.luarmor.net/files/v4/loaders/ID.lua
.\rbxenv --help                                        # every setting
```

<img src="assets/uwu-divider-iguess.png" alt="" width="100%">

<div align="center">

<img src="assets/logo.png" alt="Prostone" width="150">

## Made by Prostone

<img src="assets/icons/globe.svg" width="16" height="16" align="top" alt=""> [leakd.fr](https://leakd.fr) &emsp; <img src="assets/icons/chat.svg" width="16" height="16" align="top" alt=""> Discord: `prostone_hel`

<sub>Not affiliated with Roblox.</sub>

</div>
