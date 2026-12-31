# Prometheus Deobfuscator

This folder is the Node.js `pdeobf` CLI and its source-to-source parser/transformation pipeline for supported Prometheus-style Lua wrappers. It does not run a Roblox client or an external Lua runtime, and it cannot promise complete recovery for every fork or input. Review output before use.

## Requirements

- Node.js 18 or newer; this folder's `package.json` records the requirement.
- No external npm dependencies are declared; no `npm install` is required.
- Verified with Node.js 20.20.2 on Linux x86_64. Other platforms, including Android/ARM64, have not been tested in this workspace.

## Terminal use

From this folder:

```sh
node bin/pdeobf.js --help
node bin/pdeobf.js input.lua -o output.lua
node bin/pdeobf.js input.lua --force -o output.lua
```

`--force` bypasses marker detection, not parser limitations. It does not make unsupported syntax recoverable.

## Android, bot, and API

For Android, install Node.js 18+ in UserLAnd or Termux and run the same commands. See the parent README for platform caveats and install steps.

The separate mXv0 bot package routes `.prometheusdeobf` to this CLI. It requires Python 3.10+ plus that ZIP's Python requirements and Node.js 18+ on `PATH`. The shared [`api-server.example.js`](../api-server.example.js) exposes this CLI behind a bearer-token-protected local HTTP example; read the parent README before hosting it.

## License, credit, and takedown

Keep this folder's [`LICENSE`](LICENSE) and follow its MIT terms. Please credit mXv0 for this packaging/integration without claiming mXv0 authored the original source. This credit request does not change rights granted by the MIT license. The mXv0 maintainer may request a takedown only for rights or material they actually control; that cannot revoke compliant MIT-licensed use or override third-party rights.

mXv0 Discord: <https://discord.gg/nAVrm7z7DE>
