# POTATOHOOK-style samples: layered decode and VM analysis

## Findings

All four files use the same thin POTATOHOOK-style wrapper around a custom base85 string. The decoded string is itself a SwiftNoob self-contained-VM script. Each nested payload uses the already-recognized default header-1 format, and all four inner checksums validate. The nested bytecode reconstructs cleanly; there is no need to run `loadstring`, emulate a live executor, or ask Roblox for any values to recover the source.

The wrapper's live path is structurally:

```text
return setmetatable(wrapper_table, {}):rn()(...)
  rn() -> closure that calls wrapper_table.Sn(wrapper_table, ...)
  Sn -> base85-decode wrapper_table.e
       -> (loadstring or load)(decoded_bytes)
       -> invoke the compiled chunk with the original varargs
```

The deobfuscator replaces the base85 decode and the nested VM statically. It never performs the final compile/invoke step.

The table also includes numeric references to standard libraries and four small state-mutating functions (`Ey`, `Bn`, `Ty`, `Oi`). The runner path only needs `rn`, `Sn`, and the `e` blob; the four helpers are self-clearing decoy fields and are not called by this bootstrap path. The second argument to `setmetatable` is an empty table, so this layer is not installing a custom metatable proxy.

## Input inventory and layer sizes

| Input | Original bytes / SHA-256 | Custom-base85 chars | Decoded inner Lua bytes | Inner VM payload / checksum | Prototypes | Instructions | Constants | Reachable PC |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `sample_obf.lua (1).txt` | 75,303 / `86a11065807d30b377d75747de8d19de5d6428ed51907f71e6e33c4155ccf363` | 73,200 | 58,560 | 8,646 / `adf13676` | 1 | 288 | 51 | 274 |
| `script_obf.lua (6).txt` | 40,605 / `955dc886bd881dc869899a3c272ad3b55ba0cb3746191f6a217954de4aec530b` | 38,444 | 30,755 | 869 / `db309852` | 1 | 25 | 10 | 5 |
| `script_obf.lua (7).txt` | 42,873 / `e18c5bbb5467d58266eff579bde578a112144e2f667826a717e835e2a3c93ab7` | 40,772 | 32,617 | 1,400 / `eb8d899d` | 1 | 41 | 15 | 5 |
| `script_obf.lua (8).txt` | 42,547 / `9789123667f46cdbaa6791861fcb35330ce7348d34fdff567ee747c0dcb4a5b3` | 40,384 | 32,307 | 1,319 / `774db837` | 1 | 39 | 14 | 10 |

All outer alphabets contain 85 unique characters, but differ across samples. The decoder extracts each alphabet rather than assuming one shared mapping. Five input digits produce four bytes; a final 2–4 digit group is padded with digit 84 exactly as the Lua helper does. Each decoded result parses as Lua source, and the nested VM checksum then provides a second independent integrity check.

## Recovered source and behavior

### `sample_obf.lua (1).txt`

This is the only nontrivial program in the batch. Its normalized source is in `output/sample_obf.lua_1_recovered.lua`:

- Create a `Folder` named `PartStorm` and parent it to `workspace`.
- Build a five-entry material table: Neon, Plastic, Metal, Glass, ForceField.
- Run `for i = 1, 20`.
- Create a `Part` named `StormPart_` followed by `i`.
- Pick randomized size components from 1–6; position X/Z from -80–80 and Y from 20–150; choose RGB components from 0–255; choose a material from the five-entry table.
- Set `Anchored = false`, `CanCollide = true`, and parent each part to the folder.
- Print `spawned`, the folder's child count, and `parts`.

Its decoded prototype has 288 instructions. A numeric-for recognizer follows `NUM_FOR_CHECK`, enters the body, matches `NUM_FOR_STEP` plus the backward jump, and exits at the VM return at PC 274. The other 14 encoded instructions are after the return and unreachable.

A separate restricted mock completed in 3,676 VM steps and recorded one fake Folder, 20 fake Parts, all 20 parented to the fake folder, and one print call equivalent to `spawned`, `20`, `parts`. Random values were deterministic in-range stand-ins. No real instance was created and no Roblox/game API was called.

### `script_obf.lua (6).txt`

```lua
print("Hello World, Done Bro")
```

Only PCs 1–5 are reachable; 20 later instructions are dead tail code.

### `script_obf.lua (7).txt`

```lua
print("\240\159\144\190 Successfully Spawned Dog")
```

The four decimal byte escapes are UTF-8 for the paw-prints emoji (U+1F43E). Only PCs 1–5 are reachable; the rest of the prototype is unreachable tail code.

### `script_obf.lua (8).txt`

```lua
local VMs = "VM Bro Lol Sorry Fake"
print(VMs)
```

The prototype returns at PC 10; instructions after it are unreachable.

## VM/control-flow details

The nested layer uses the same header-1 SwiftNoob bytecode format previously recovered: big-endian prototype sections, a 256-entry opcode permutation, seeded constant-string XOR, and a rolling 32-bit payload checksum. The default instruction record is an opcode field plus six signed operands. Each of these inputs has exactly one prototype.

Relevant operations for this batch:

- `GET_NAME`, `PUSH_CONST`, `CALL`, and `RETURN` recover the three short print scripts.
- `PUSH_MARKED_VALUE` duplicates a stack value relative to the current marker; that supports the large sample's compiler temporaries.
- `TABLE_GET`/`TABLE_SET`, `SAVE_REGISTER`/`PUSH_REGISTER`, and local scope operations reconstruct the Roblox-like property assignments and table literal.
- `NUM_FOR_CHECK` tests the loop's init/limit/step registers; `NUM_FOR_STEP` increments the loop register; a backward `JUMP` returns to the check. The devirtualizer structures that pattern as a numeric `for` instead of simulating it to guess source.

The inner wrapper includes anti-analysis code, but the decoder reads the literal payload tables and validates their checksum without evaluating any of those checks. The outer shell's compile-and-call step is also bypassed: it is data-decoded and parsed only.

## Canonical dependency names and files

The bundle follows the current GitHub directory names under `src/deobfuscators/`:

- `src/deobfuscators/Prometheus Rust/prom_deobf/` — vendored Lua AST parser used to read the wrappers and inner source; includes its MIT license and the separate Prometheus-Rust VM-template notice.
- `src/deobfuscators/Swiftnoob/` — vendored SwiftNoob payload decoder and bounded VM support. Its parser path is adjusted to the bundled `Prometheus Rust` sibling.
- `Prometheus` is a distinct sibling deobfuscator and is not used by this PotatoHook tool.

The source modules were checked against the current `mizcanscripts/mXv0` repository files; the parser and SwiftNoob source hashes match, with the stated Swiftnoob path adjustment.

## Files

- `Potatohook/deobfuscator.py` — custom-base85 extraction plus nested SwiftNoob decode/devirtualization driver.
- `Potatohook/output/*_inner_swiftnoob.lua` — base85-decoded intermediate scripts.
- `Potatohook/output/*_recovered.lua` — normalized, reachable source equivalents.
- `Potatohook/output/*_payload.bin` — validated inner payload bytes.
- `Potatohook/output/*_analysis.json` — full nested constants/instruction listings and per-sample mock summaries.
- `Potatohook/test_deobfuscator.py` — regression tests for all four wrappers.

This deobfuscator is verified for these four samples and their nested header-1 VM. Hard/xhard modes and general conditional-flow reconstruction remain outside the current implementation.
