# SwiftNoob analysis: seven samples

## Outcome

All seven samples now decode successfully in the default header-1 format. The devirtualizer recovers the reachable Lua-like source for all seven. The five newly supplied inputs added two useful cases: a local assignment copied through a stack marker, and a 313-instruction Roblox-flavored program with a numeric `for` loop and table/property operations.

No obfuscated Lua source was run. The larger program was checked in a bounded Python VM against a fully fake, allowlisted Roblox-like world; no live game APIs, network, filesystem, or external effects were available to that mock.

## Sample inventory

| Input | Bytes / SHA-256 | Clear payload | Checksum | Prototypes | Instructions | Constants |
|---|---:|---:|---:|---:|---:|---:|
| `script_obf.lua (1).txt` | 35,728 / `ce94d1c2c550ab515b439cc739c51caacba5517d9490bc6061b3de12ab254b97` | 1,796 | `93eab2a2` | 1 | 52 | 19 |
| `script_obf.lua.txt` | 35,060 / `7775100cef7b54b6e354ca8a58a1f67ff79c2c0ab45fa59f2f15b11343490a5c` | 1,600 | `d4caecb9` | 1 | 48 | 18 |
| `script_obf.lua (2).txt` | 33,930 / `e6b7122555a2fc9a8c70272e9d1014de561eb0120a4cf5464271a7ecafd7a995` | 1,291 | `ac070db0` | 1 | 38 | 13 |
| `script_obf.lua (3).txt` | 33,774 / `16225b5663d5344f119f88db5ab2d662061dff540048be64a656c8173cb629c1` | 1,263 | `5abd2a12` | 1 | 36 | 16 |
| `script_obf.lua (4).txt` | 36,744 / `5a12d056ff55cfaa22c1ceeebb3f9914bcb69272d403745f5224a6e494a1df16` | 2,088 | `6f2601cd` | 1 | 63 | 21 |
| `script_obf.lua (5).txt` | 34,705 / `ad5d77987219276fc573273e405a8f3059cc12515738251400b05411be9a10ab` | 1,507 | `f661ed2f` | 1 | 45 | 16 |
| `sample_obf.lua.txt` | 63,013 / `692b429ca78da06fcde78eb99eefe9f7dcae82fed90139d1f153972a6ca84424` | 9,425 | `7c75c4b6` | 1 | 313 | 59 |

All seven carry header byte `1` (`hard=false`, `xhard=false`), use the default section order, and pass the decoded payload's trailing big-endian checksum. Each payload parser reaches exactly the byte before the four-byte checksum.

## Recovered behavior

Five samples have the same five-instruction live prefix: fetch global `print`, mark the call stack, push constant 2, call with one argument and zero results, then return. Their recovered calls are:

- `script_obf.lua (1).txt`: `print("you've successfully deobfuscated it, feel free to make a deobfuscator")`
- `script_obf.lua (2).txt`: `print("Hey, Its Me Its Verity")`
- `script_obf.lua (3).txt`: `print("Ask Me Anything")`
- `script_obf.lua (4).txt`: `print("I Know About A Million Things")`
- `script_obf.lua.txt`: one `print` call containing an offensive racial slur; the output Lua preserves it verbatim.

In each, the VM returns at instruction 5. All remaining decoded instructions in those prototypes are unreachable tail code.

`script_obf.lua (5).txt` exercises opcode 18, which copies a stack value relative to the most recent stack marker (it is **not** a vararg read). Its recovered equivalent is:

```lua
local VERITY = "I'll Do Everything"
print(VERITY)
```

The larger `sample_obf.lua.txt` recovers to:

```lua
local folder = Instance.new("Folder")
folder.Name = "PartStorm"
folder.Parent = workspace
local materials = {Enum.Material.Neon, Enum.Material.Plastic, Enum.Material.Metal, Enum.Material.Glass, Enum.Material.ForceField}
for i = 1, 20, 1 do
    local part = Instance.new("Part")
    part.Name = ("StormPart_" .. i)
    part.Size = Vector3.new(math.random(1, 6), math.random(1, 6), math.random(1, 6))
    part.Position = Vector3.new(math.random((-80), 80), math.random(20, 150), math.random((-80), 80))
    part.Color = Color3.fromRGB(math.random(0, 255), math.random(0, 255), math.random(0, 255))
    part.Material = materials[math.random(1, (#materials))]
    part.Anchored = false
    part.CanCollide = true
    part.Parent = folder
end
print("spawned", (#folder:GetChildren()), "parts")
```

The VM has 313 encoded instructions; the structured source reaches the return at instruction 274. The loop recognizer matches `NUM_FOR_CHECK`, its body, `NUM_FOR_STEP`, and the backward jump. The recovered behavior creates a folder named `PartStorm`, parents it to `workspace`, then creates and parents 20 named parts with randomized size, position, color, and one of five materials.

### Bounded mock result for the larger sample

The isolated fake world used deterministic, in-range `math.random` values and only fake `Folder`/`Part` instances, fake `Vector3`/`Color3` constructors, the listed Enum entries, a fake `workspace`, `GetChildren`, and a recording `print`. It completed in 3,676 VM steps and recorded:

- 1 fake Folder and 20 fake Parts;
- folder name `PartStorm`, parented to the fake workspace;
- all 20 parts parented to that folder;
- print arguments equivalent to `spawned`, `20`, `parts`.

The real Lua and Roblox runtime were never invoked. Mocked random values are for safe control-flow verification, not a prediction of a live run's random properties.

## Decoder notes

The outer payload uses a rolling XOR stream driven by the 16-byte seed table. The two 16-bit states start as:

```text
s1 = (tbl3[1]*256 + tbl3[2]*17 + tbl3[3]*31 + 4660) mod 65536
s2 = (tbl3[4]*256 + tbl3[5]*17 + tbl3[6]*31 + 57005) mod 65536
```

For zero-based offset `j`, update `s1 = (s1*251 + 17) mod 65536`; XOR the encrypted byte with `floor(s1/256) XOR (s2 mod 256) XOR ((j*31) mod 256)`; then update `s2 = (s2*197 + clear_byte + (j mod 251)) mod 65536`. A hash starting at 5381 applies `h = (h*33 + clear_byte) mod 2^32` to all but the final four payload bytes. The trailer is the big-endian hash.

The clear stream begins with a header and big-endian prototype count. Each default-mode instruction has one encoded opcode field plus six signed 32-bit operands. The opcode is reverse-mapped through the 256-entry permutation. Strings/numbers use a second seed- and index-dependent XOR stream; non-triggered anti-analysis offsets recover the constants without evaluating the wrapper.

Opcode 18 (`PUSH_MARKED_VALUE`) reads `stack[marker + operand + 1]` in the VM's 1-based stack notation. Calls with operand `-2` use the marked base as the function slot and consume the remaining stack values as arguments. Correctly modeling both details enabled the local-temp and open-argument patterns in the new sample.

## Files and limits

- `deobfuscator.py` — AST table extraction, payload/constant decoder, JSON and artifact writer.
- `advanced_vm.py` — symbolic source reconstruction and bounded fake-world interpreter.
- `test_deobfuscator.py` — regression tests for all seven samples.
- `output/*_recovered.lua` — normalized recovered source equivalents.
- `output/*_decoded.json` — full decoded constants/instructions and devirtualization results; the large sample also includes its mock summary.
- `output/*_payload.bin` — checksum-validated clear payloads.

This remains a default-header implementation. Hard/xhard modes, generic-for reconstruction, arbitrary closures, and broader conditional-flow structuring are not implemented; unsupported reachable instructions stop with a diagnostic rather than being guessed.
